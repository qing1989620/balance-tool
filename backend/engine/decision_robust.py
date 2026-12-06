"""有限候选分布鲁棒决策（DRO）。

旧口径只报“期望净现金流最大”。对代账机构来说，更关键的是：
    如果审核延迟、税额被核减、甚至没通过，哪条路径最不后悔？

这里采用 2026 年常见的三目标做法：
- 最大期望净现金流；
- 最小 CVaR（最坏 5% 尾部的平均损失）；
- 最小最大后悔（每个情景下相对最优路径的差额，取最大值）。

候选情景集是“情景”，不是概率预测：默认等权，必须用本地审核数据校准后才能
对外宣称概率。没有校准数据时，`robust`（最小最大后悔）比 `expected` 更稳。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from types import SimpleNamespace
from typing import Any

from engine import cashflow
from engine.models import EnterpriseProfile


@dataclass(frozen=True)
class RobustScenario:
    """一个候选情景：退税实现比例 + 额外延迟。"""

    name: str
    refund_factor: float
    extra_delay_days: int = 0
    weight: float = 1.0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "refund_factor": round(self.refund_factor, 4),
            "extra_delay_days": self.extra_delay_days,
            "weight": round(self.weight, 4),
            "note": self.note,
        }


# 默认情景集：等权、示意，不是概率预测。
# 因子 0 = 未通过；0.85/0.6 = 核减；extra_delay_days 是审核/到账额外延迟。
DEFAULT_SCENARIOS: tuple[RobustScenario, ...] = (
    RobustScenario("基准", 1.0, 0, note="按名义退税额、基准审核周期"),
    RobustScenario("延迟", 1.0, 60, note="审核/到账延迟 60 天"),
    RobustScenario("核减15%", 0.85, 30, note="申报口径差异导致核减 15%"),
    RobustScenario("核减40%", 0.6, 90, note="较不利的核减与延迟"),
    RobustScenario("未通过", 0.0, 0, note="资格或审核未通过，退税额为 0"),
)


def _normalise(scenarios: list[RobustScenario] | None) -> list[RobustScenario]:
    items = list(scenarios or DEFAULT_SCENARIOS)
    if not items:
        raise ValueError("至少需要一个情景")
    total = sum(max(0.0, item.weight) for item in items)
    if total <= 0:
        raise ValueError("情景权重之和必须大于 0")
    return [
        RobustScenario(
            name=item.name,
            refund_factor=max(0.0, min(1.0, float(item.refund_factor))),
            extra_delay_days=max(0, int(item.extra_delay_days)),
            weight=max(0.0, float(item.weight)) / total,
            note=item.note,
        )
        for item in items
    ]


def _weighted_quantile(values: list[tuple[float, float]], q: float) -> float:
    """values = [(net, weight)]，返回加权分位数。"""
    ordered = sorted(values, key=lambda pair: pair[0])
    target = max(0.0, min(1.0, q)) * sum(weight for _, weight in ordered)
    cumulative = 0.0
    for net, weight in ordered:
        cumulative += weight
        if cumulative >= target:
            return net
    return ordered[-1][0]


def _weighted_cvar(values: list[tuple[float, float]], alpha: float = 0.05) -> float:
    """最坏 alpha 尾部的加权平均；alpha=0.05 即最坏 5%。"""
    ordered = sorted(values, key=lambda pair: pair[0])
    total = sum(weight for _, weight in ordered)
    target = max(0.0, min(1.0, alpha)) * total
    if target <= 0:
        return ordered[0][0]
    used = 0.0
    tail = 0.0
    for net, weight in ordered:
        take = min(weight, target - used)
        if take <= 0:
            break
        tail += net * take
        used += take
        if used >= target - 1e-12:
            break
    return tail / used if used else ordered[0][0]


def _path_outcomes(
    path: Any,
    scenarios: list[RobustScenario],
    capital_rate: float,
) -> list[dict[str, Any]]:
    outcomes = []
    for scenario in scenarios:
        refund = float(path.refund) * scenario.refund_factor
        delay = int(path.timeline_days) + scenario.extra_delay_days
        capital_cost = float(path.cost) * capital_rate * delay / 365.0
        net = refund - float(path.cost) - capital_cost
        outcomes.append(
            {
                "scenario": scenario.name,
                "refund": refund,
                "delay_days": delay,
                "capital_cost": capital_cost,
                "net": net,
            }
        )
    return outcomes


def analyze(
    profile: EnterpriseProfile,
    as_of: date | None = None,
    capital_rate: float = 0.06,
    scenarios: list[RobustScenario] | None = None,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """对 P0/P1/P2 做期望、CVaR、最小最大后悔三目标评估。"""
    scenario_list = _normalise(scenarios)
    decision = cashflow.simulate(profile, as_of=as_of)

    # 显式的不操作基线：P0 在不符合资格时不是“可执行策略”，不能拿它当推荐；
    # N0 才是“什么都不做”的基线，用于回答“是否值得为退税花钱修复”。
    do_nothing = SimpleNamespace(
        id="N0",
        name="不操作（基线）",
        cost=0.0,
        refund=0.0,
        timeline_days=0,
        feasible=True,
    )

    strategies: list[dict[str, Any]] = []
    for path in [do_nothing, *decision.paths]:
        outcomes = _path_outcomes(path, scenario_list, capital_rate)
        pairs = [
            (outcome["net"], scenario.weight)
            for outcome, scenario in zip(outcomes, scenario_list)
        ]
        expected = sum(net * weight for net, weight in pairs)
        worst = min(net for net, _ in pairs)
        cvar = _weighted_cvar(pairs, alpha)
        positive_weight = sum(weight for net, weight in pairs if net > 0)
        strategies.append(
            {
                "id": path.id,
                "name": path.name,
                "cost": round(float(path.cost), 2),
                "nominal_refund": round(float(path.refund), 2),
                "timeline_days": path.timeline_days,
                "feasible": path.feasible,
                "metrics": {
                    "expected_net": round(expected, 2),
                    "worst_case_net": round(worst, 2),
                    "cvar": round(cvar, 2),
                    "p10": round(_weighted_quantile(pairs, 0.10), 2),
                    "p50": round(_weighted_quantile(pairs, 0.50), 2),
                    "p90": round(_weighted_quantile(pairs, 0.90), 2),
                    "prob_positive": round(positive_weight, 4),
                },
                "scenario_nets": {
                    outcome["scenario"]: round(outcome["net"], 2) for outcome in outcomes
                },
                "outcomes": [
                    {
                        "scenario": outcome["scenario"],
                        "refund": round(outcome["refund"], 2),
                        "delay_days": outcome["delay_days"],
                        "capital_cost": round(outcome["capital_cost"], 2),
                        "net": round(outcome["net"], 2),
                    }
                    for outcome in outcomes
                ],
            }
        )

    # 只在可执行策略里选“最优”和“推荐”，避免把不可申请的 P0 当成基准。
    feasible_strategies = [strategy for strategy in strategies if strategy["feasible"]]
    recommendation_pool = feasible_strategies or strategies

    # 每个情景下可执行路径的最优净现金流
    best_by_scenario: dict[str, float] = {}
    for scenario in scenario_list:
        best_by_scenario[scenario.name] = max(
            strategy["scenario_nets"][scenario.name] for strategy in recommendation_pool
        )

    for strategy in strategies:
        regrets = [
            best_by_scenario[scenario.name] - strategy["scenario_nets"][scenario.name]
            for scenario in scenario_list
        ]
        weighted_regret = sum(
            regret * scenario.weight for regret, scenario in zip(regrets, scenario_list)
        )
        strategy["metrics"]["max_regret"] = round(max(regrets), 2)
        strategy["metrics"]["expected_regret"] = round(weighted_regret, 2)

    def pick(key: str, reverse: bool = True) -> dict[str, Any] | None:
        return (
            max(recommendation_pool, key=lambda item: item["metrics"][key])
            if reverse
            else min(recommendation_pool, key=lambda item: item["metrics"][key])
        )

    expected_best = pick("expected_net")
    cvar_best = pick("cvar")
    robust_best = min(
        recommendation_pool,
        key=lambda item: (item["metrics"]["max_regret"], -item["metrics"]["expected_net"]),
    )

    def brief(item: dict[str, Any] | None) -> dict[str, Any] | None:
        if item is None:
            return None
        return {
            "id": item["id"],
            "name": item["name"],
            "expected_net": item["metrics"]["expected_net"],
            "cvar": item["metrics"]["cvar"],
            "max_regret": item["metrics"]["max_regret"],
        }

    return {
        "as_of": (as_of or date.today()).isoformat(),
        "alpha": alpha,
        "capital_rate": capital_rate,
        "scenarios": [scenario.to_dict() for scenario in scenario_list],
        "strategies": strategies,
        "best_by_scenario": {
            name: round(value, 2) for name, value in best_by_scenario.items()
        },
        "recommended": {
            "expected": brief(expected_best),
            "cvar": brief(cvar_best),
            "robust": brief(robust_best),
        },
        "nominal_recommendation": decision.recommended_path_id,
        "notes": [
            "默认情景集为等权示意，不是概率预测；上线前必须用本地审核/到账数据校准权重。",
            "refund_factor=0 表示未通过；0.85/0.6 表示核减，不代表已发生的频率。",
            "N0 是“不操作”基线；P0 在不满足资格时不可执行，不会被推荐。",
            "CVaR 取最坏 alpha 尾部的加权平均；max_regret 是每个情景下相对最优路径的最大差额。",
            "CVaR 单目标在存在 N0 时会偏向不操作；应结合 expected 与 robust 一起看。",
            "没有校准数据时，优先参考 robust（最小最大后悔），不要只报 expected。",
        ],
        "policy_citations": [
            "国家税务总局公告2025年第12号：信用评价与修复规则",
            "财政部 税务总局公告2025年第7号：留抵退税分档规则",
            "国家税务总局公告2025年第20号：以申请时信用级别确定资格",
        ],
    }
