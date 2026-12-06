"""M3 贝叶斯分层漏斗（Beta 先验 + 精度超先验）。

旧 M3 的做法是“每层独立均匀 + Gaussian copula”，输出一个 P10/P50/P90。
问题：
- 每层区间被当成独立均匀分布，层间不确定性的“精度”没有共享；
- copula 只是事后加宽区间，不是概率模型；
- 没有先验敏感性分析，无法回答“结论是不是靠某个拍的区间”。

这里改成：
- 每层用 Beta 先验，均值为区间中点，集中度 kappa 由区间宽度反推；
- 对 kappa 设一个共同的 log-normal 超先验，层间只对“精度”做部分汇聚，
  不对“均值”做汇聚——因为各层含义不同（信用、行业、金额、记录），
  强行把均值拉向共同中心会制造偏差；
- Monte Carlo 传播不确定性，输出每层后验区间与总量 P10/P50/P90；
- 做先验敏感性（区间收窄/放宽）与先验预测覆盖率，而不是假装有观测数据。

边界：这是“先验 + 结构”的不确定性传播，不是从真实分层计数拟合出的后验。
没有观测计数时，不能把它当成绝对人数结论。
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

from engine.policy_funnel import SCENARIOS, FunnelScenario, Layer

_MODEL = "hierarchical-beta"


@dataclass(frozen=True)
class BetaPrior:
    mean: float
    low: float
    high: float
    kappa: float
    alpha: float
    beta: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean": round(self.mean, 4),
            "low": round(self.low, 4),
            "high": round(self.high, 4),
            "kappa": round(self.kappa, 2),
            "alpha": round(self.alpha, 2),
            "beta": round(self.beta, 2),
        }


def _clamp01(value: float) -> float:
    return max(1e-6, min(1.0 - 1e-6, float(value)))


def beta_prior(low: float, high: float) -> BetaPrior:
    """用区间中点与半宽拟合 Beta 先验。

    sd ≈ (high-low)/4，使区间大致覆盖 95% 先验质量；
    kappa = mean(1-mean)/sd² - 1，再夹到 [2, 1000]，避免退化。
    """
    low = _clamp01(low)
    high = _clamp01(high)
    if low > high:
        low, high = high, low
    mean = _clamp01((low + high) / 2.0)
    sd = max((high - low) / 4.0, 1e-4)
    kappa = mean * (1.0 - mean) / (sd * sd) - 1.0
    kappa = max(2.0, min(1000.0, kappa))
    alpha = mean * kappa
    beta = (1.0 - mean) * kappa
    return BetaPrior(mean=mean, low=low, high=high, kappa=kappa, alpha=alpha, beta=beta)


def _percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(len(ordered) * q)))
    return ordered[index]


def _priors_for(scenario: FunnelScenario, spread: float = 1.0) -> list[BetaPrior]:
    """spread=1 用原区间；<1 收窄、>1 放宽，用于敏感性分析。"""
    priors = []
    for layer in scenario.layers:
        mean = (layer.low + layer.high) / 2.0
        low = mean - (mean - layer.low) * spread
        high = mean + (layer.high - mean) * spread
        priors.append(beta_prior(low, high))
    return priors


def simulate(
    scenario: FunnelScenario,
    samples: int = 20_000,
    seed: int = 42,
    spread: float = 1.0,
    kappa_sigma: float = 0.5,
    layer_sigma: float = 0.15,
) -> dict[str, Any]:
    """分层 Beta Monte Carlo：层均值固定，精度共享超先验。"""
    samples = max(1000, min(200_000, int(samples)))
    rng = random.Random(seed)
    priors = _priors_for(scenario, spread=spread)
    base_kappa = math.exp(sum(math.log(p.kappa) for p in priors) / len(priors))

    totals: list[float] = []
    layer_values: list[list[float]] = [[] for _ in priors]
    coverage_hits = [0 for _ in priors]

    for _ in range(samples):
        # 一次抽样决定本轮的“整体精度”，层间只加很小的抖动。
        kappa_global = math.exp(rng.gauss(math.log(base_kappa), kappa_sigma))
        ratio = 1.0
        for index, (prior, layer) in enumerate(zip(priors, scenario.layers)):
            kappa_layer = math.exp(rng.gauss(math.log(kappa_global), layer_sigma))
            alpha = max(1e-3, prior.mean * kappa_layer)
            beta = max(1e-3, (1.0 - prior.mean) * kappa_layer)
            value = rng.betavariate(alpha, beta)
            ratio *= value
            layer_values[index].append(value)
            if prior.low <= value <= prior.high:
                coverage_hits[index] += 1
        totals.append(scenario.total * ratio)

    totals.sort()
    layer_rows = []
    for index, (layer, prior) in enumerate(zip(scenario.layers, priors)):
        values = layer_values[index]
        layer_rows.append(
            {
                "name": layer.name,
                "prior": prior.to_dict(),
                "posterior": {
                    "mean": round(sum(values) / len(values), 4),
                    "p10": round(_percentile(values, 0.10), 4),
                    "p50": round(_percentile(values, 0.50), 4),
                    "p90": round(_percentile(values, 0.90), 4),
                    "prior_predictive_coverage": round(coverage_hits[index] / len(values), 3),
                },
                "basis": layer.basis,
            }
        )

    p10 = _percentile(totals, 0.10)
    p50 = _percentile(totals, 0.50)
    p90 = _percentile(totals, 0.90)
    return {
        "model": _MODEL,
        "key": scenario.key,
        "title": scenario.title,
        "audience": scenario.audience,
        "total": scenario.total,
        "total_unit": scenario.total_unit,
        "total_basis": scenario.total_basis,
        "samples": samples,
        "seed": seed,
        "spread": spread,
        "kappa_base": round(base_kappa, 2),
        "layers": layer_rows,
        "estimate": {
            "p10": round(p10, 2),
            "p50": round(p50, 2),
            "p90": round(p90, 2),
            "mean": round(sum(totals) / len(totals), 2),
            "unit": scenario.total_unit,
        },
        "coverage_p50": round(p50 / scenario.total * 100, 3),
        "interval_width": round(p90 - p10, 2),
        "notes": [
            "层均值来自现有区间中点；层间只对精度做部分汇聚，不对均值做汇聚。",
            "这是先验 + 结构的不确定性传播，不是从真实分层计数拟合的后验。",
            "prior_predictive_coverage 只检验先验区间是否自洽，不是观测数据的后验预测。",
            "没有观测计数时，不能把 P50 当绝对人数结论；只能用于相对比较与敏感性分析。",
        ],
    }


def prior_sensitivity(
    scenario: FunnelScenario,
    samples: int = 5_000,
    seed: int = 42,
    spreads: tuple[float, ...] = (0.8, 1.0, 1.2),
) -> dict[str, Any]:
    rows = []
    for spread in spreads:
        result = simulate(scenario, samples=samples, seed=seed, spread=spread)
        rows.append(
            {
                "spread": spread,
                "p10": result["estimate"]["p10"],
                "p50": result["estimate"]["p50"],
                "p90": result["estimate"]["p90"],
                "interval_width": result["interval_width"],
            }
        )
    p50s = [row["p50"] for row in rows]
    return {
        "scenario": scenario.key,
        "samples": samples,
        "rows": rows,
        "p50_range": [min(p50s), max(p50s)],
        "stable": (max(p50s) - min(p50s)) / max(1.0, min(p50s)) < 0.15,
        "note": "区间 ±20% 变化下 P50 的相对变动；stable=true 仅表示结论不敏感，不表示结论正确。",
    }


def analyze(key: str, samples: int = 20_000, seed: int = 42, sensitivity: bool = True) -> dict[str, Any]:
    scenario = SCENARIOS.get(key)
    if scenario is None:
        raise KeyError(f"未知场景：{key}")
    result = simulate(scenario, samples=samples, seed=seed)
    if sensitivity:
        result["sensitivity"] = prior_sensitivity(scenario, samples=min(samples, 5_000), seed=seed)
    return result
