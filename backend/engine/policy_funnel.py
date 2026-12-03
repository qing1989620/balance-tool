"""政策触达漏斗（M3）。

痛点四说"政策鸿沟具有规模性"，但分母不可观测：没人知道有多少主体本该享受。
本模块用分层漏斗 + 蒙特卡洛给出覆盖率的**区间分布**，而不是一个拍脑袋的点估计。

方法论要点：
- 每层只给区间，不给点值；区间来自公开统计或明确标注的假设。
- 逐层相乘会放大误差，所以用抽样而非解析相乘。
- 输出 P10/P50/P90 三个分位，并明确"这是估计，不是统计"。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Layer:
    name: str
    low: float
    high: float
    basis: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "low": self.low, "high": self.high, "basis": self.basis}


@dataclass
class FunnelScenario:
    key: str
    title: str
    audience: str
    total: float
    total_unit: str
    total_basis: str
    layers: list[Layer] = field(default_factory=list)


SCENARIOS: dict[str, FunnelScenario] = {
    "refund": FunnelScenario(
        key="refund",
        title="留抵退税：谁能真正退到",
        audience="b",
        total=5466.9,
        total_unit="万户",
        total_basis="2026 年纳税缴费信用评价主体 5466.9 万户（税务总局公开数据）",
        layers=[
            Layer("信用达到 A/B 级", 0.60, 0.76,
                  "A 级 788.4 万户占 14.4%；B 级按守信主体 4711.1 万户推算"),
            Layer("属于制造业等四行业", 0.25, 0.35,
                  "按四行业增加值占 GDP 比重估算，非户数口径，存在高估"),
            Layer("新增留抵不低于 50 万元", 0.10, 0.20,
                  "中小微企业留抵规模分布，缺乏公开分户数据，区间较宽"),
            Layer("前 36 个月无骗税虚开", 0.90, 0.97,
                  "按严重失信主体占比反推"),
        ],
    ),
    "pension": FunnelScenario(
        key="pension",
        title="个人养老金：12000 元额度谁在用",
        audience="c",
        total=10.7,
        total_unit="亿人",
        total_basis="基本养老保险参保人数约 10.7 亿（人社部年度统计公报）",
        layers=[
            Layer("属于城镇职工参保（有税可抵）", 0.35, 0.42,
                  "职工养老参保约 5.2 亿，占全部参保约 4 成"),
            Layer("综合所得达到纳税线", 0.25, 0.35,
                  "起征点 6 万元/年，实际纳税人群占比"),
            Layer("了解并开立账户", 0.20, 0.40,
                  "个人养老金制度全面实施后的开户率，公开数据有限"),
            Layer("当年实际缴存", 0.30, 0.55,
                  "开户后实际缴存比例，各地差异大"),
        ],
    ),
    "startup": FunnelScenario(
        key="startup",
        title="重点群体创业扣减：2 万元谁领到了",
        audience="c",
        total=1179.0,
        total_unit="万人",
        total_basis="2026 届高校毕业生规模约 1179 万（教育部）",
        layers=[
            Layer("毕业年度内实际创业", 0.02, 0.05,
                  "高校毕业生创业率，含个体工商户与合伙"),
            Layer("办理个体工商户登记", 0.50, 0.80,
                  "创业形式中选择个体户的比例"),
            Layer("知晓并可申请该扣减", 0.30, 0.60,
                  "政策知晓率，缺乏权威统计，区间较宽"),
            Layer("完成申领", 0.40, 0.75,
                  "知晓者中的实际申领率"),
        ],
    ),
}


def _norm_cdf(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def simulate(
    scenario: FunnelScenario,
    samples: int = 100_000,
    seed: int = 42,
    correlation: float = 0.0,
) -> dict[str, Any]:
    """蒙特卡洛模拟：每层采样后相乘，输出覆盖率分布。

    correlation > 0 时用 Gaussian copula 引入层间正相关：
    现实中"信用好"的主体往往"行业也符合"，各层独立假设会低估分布的宽度。
    correlation = 0 即退化为独立均匀采样。
    """
    rng = random.Random(seed)
    layers = scenario.layers
    rho = max(0.0, min(0.95, correlation))
    common_scale = rho
    idio_scale = math.sqrt(max(0.0, 1 - rho * rho))

    values: list[float] = []
    for _ in range(samples):
        common = rng.gauss(0, 1) if rho > 0 else 0.0
        ratio = 1.0
        for layer in layers:
            if rho > 0:
                z = common_scale * common + idio_scale * rng.gauss(0, 1)
                u = _norm_cdf(z)
            else:
                u = rng.random()
            ratio *= layer.low + u * (layer.high - layer.low)
        values.append(scenario.total * ratio)

    values.sort()

    def pct(p: float) -> float:
        idx = min(len(values) - 1, max(0, int(len(values) * p)))
        return values[idx]

    # 逐层留存的中位估计，用于画漏斗
    funnel = []
    remain = scenario.total
    for layer in layers:
        mid = (layer.low + layer.high) / 2
        remain *= mid
        funnel.append(
            {
                "layer": layer.name,
                "ratio_mid": round(mid, 3),
                "remain": round(remain, 2),
                "basis": layer.basis,
            }
        )

    return {
        "key": scenario.key,
        "title": scenario.title,
        "audience": scenario.audience,
        "total": scenario.total,
        "total_unit": scenario.total_unit,
        "total_basis": scenario.total_basis,
        "layers": [l.to_dict() for l in layers],
        "funnel": funnel,
        "estimate": {
            "p10": round(pct(0.10), 2),
            "p50": round(pct(0.50), 2),
            "p90": round(pct(0.90), 2),
            "unit": scenario.total_unit,
        },
        "coverage_p50": round(pct(0.50) / scenario.total * 100, 3),
        "interval_width": round(pct(0.90) - pct(0.10), 2),
        "samples": samples,
        "correlation": rho,
        "caveats": [
            "各层比例为公开统计推算或明确标注的假设，非分户实测",
            "逐层独立假设忽略了相关性，实际分布可能更窄",
            "结果用于比较不同政策的相对鸿沟，不作为绝对人数结论",
        ],
    }


def list_scenarios() -> list[dict[str, str]]:
    return [
        {"key": s.key, "title": s.title, "audience": s.audience, "total": f"{s.total}{s.total_unit}"}
        for s in SCENARIOS.values()
    ]
