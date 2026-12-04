"""经济学曲线引擎：把文献里的机制变成可复算的纯函数。

设计约束与 engine/ 其它模块完全一致：
    不访问网络、不读数据库、不调模型；输入是普通参数，输出是可序列化的 dict。
每条曲线都返回 `caveats`，明确标注参数不可直接外推——这是文献综述的诚实要求。

文献依据见 `papers/经济学机制融入平台方案.md`：
    laffer_curve          NBER WP 34945 (2026)
    compliance_cycle      Economics of Governance 27:57 (2026)
    adoption_curve        NBER WP 35632 (2026)
    salience_probability  NBER WP 35741 (2026)
    refund_present_value  NBER WP 35208 (2026)
    fiscal_drag           OECD Taxing Wages 2026
    complexity_fee        Tax Complexity Index / complexity fee 讨论
"""

from __future__ import annotations

import math
from typing import Any

from engine import individual

# ---- 参数锚点：全部标注为"先验区间"，不是中国本地估计 ----
ETI_PRIOR = {"low": 0.08, "mid": 0.79, "high": 1.90}
ETI_SOURCE = "NBER WP 34945 (2026)：16 国企业所得税弹性 0.08–1.9，均值 0.79"


def laffer_curve(
    elasticity: float = ETI_PRIOR["mid"],
    base: float = 1_000_000.0,
    current_tax_rate: float = 0.13,
    steps: int = 41,
) -> dict[str, Any]:
    """常弹性拉弗曲线：Y(τ)=Y₀(1−τ)^ε，R(τ)=τ·Y(τ)。

    峰值 τ* = 1/(1+ε)。这是简化式，未包含分配权重与外部性。
    """
    eps = max(0.0, min(5.0, float(elasticity)))
    base = max(0.0, float(base))
    peak = 1.0 / (1.0 + eps)
    points = []
    for i in range(steps):
        tau = 0.80 * i / (steps - 1)
        taxable = base * (1.0 - tau) ** eps
        revenue = tau * taxable
        points.append({
            "tax_rate": round(tau, 4),
            "taxable_income": round(taxable, 2),
            "revenue": round(revenue, 2),
        })
    peak_revenue = peak * base * (1.0 - peak) ** eps
    current = max(0.0, min(0.80, float(current_tax_rate)))
    current_revenue = current * base * (1.0 - current) ** eps
    return {
        "elasticity": eps,
        "peak_tax_rate": round(peak, 4),
        "peak_revenue": round(peak_revenue, 2),
        "current_tax_rate": current,
        "current_revenue": round(current_revenue, 2),
        "revenue_loss_vs_peak": round(peak_revenue - current_revenue, 2),
        "position": "峰左侧（加税仍增收）" if current < peak else "峰右侧（加税反而减收）",
        "curve": points,
        "elasticity_prior": ETI_PRIOR,
        "policy_citations": [ETI_SOURCE],
        "caveats": [
            "常弹性设定是简化式，现实最优税率还受分配权重与外部性影响",
            "bunching 估计量在偏好异质性分布未知时不可识别，不能用截面聚集反推 ε",
            "ε=0.79 为跨国均值，仅作先验，不可直接作为中国小微企业的估计值",
        ],
    }


def compliance_cycle(
    tax_rate: float = 0.13,
    penalty: float = 1.5,
    audit_effectiveness: float = 0.6,
    audit_cost: float = 0.20,
    accountability: float = 0.0,
    beta: float = 0.5,
    x0: float = 0.70,
    y0: float = 0.30,
    days: int = 240,
) -> dict[str, Any]:
    """两群体复制者动态：纳税人诚实比例 x 与稽查单位比例 y 共同演化。

    按 Economics of Governance 27:57 (2026) 的式 (13)(14)：
        ẋ = x(1−x)(1−β)Y[α(τ+φ)y − τ]
        ẏ = y(1−y)Y{α(1−β)[φ+(1+λ)τ](1−x) − Cτ}
    内点基准：p_I* = τ/[α(τ+φ)]，q_C* = τC/{α(1−β)[φ+(1+λ)τ]}
    """
    tau = max(0.01, float(tax_rate))
    phi = max(0.0, float(penalty))
    alpha = max(0.05, min(1.0, float(audit_effectiveness)))
    cost = max(0.01, float(audit_cost))
    lam = max(0.0, float(accountability))
    b = max(0.05, min(0.95, float(beta)))
    income = 1.0
    dt = 0.05

    p_star = tau / (alpha * (tau + phi))
    q_star = (tau * cost) / (alpha * (1.0 - b) * (phi + (1.0 + lam) * tau))

    x, y = max(0.01, min(0.99, float(x0))), max(0.01, min(0.99, float(y0)))
    traj: list[dict[str, float]] = []
    for step in range(days):
        dx = x * (1.0 - x) * (1.0 - b) * income * (alpha * (tau + phi) * y - tau)
        dy = y * (1.0 - y) * income * (
            alpha * (1.0 - b) * (phi + (1.0 + lam) * tau) * (1.0 - x) - cost * tau
        )
        traj.append({"step": step, "honest_share": round(x, 5), "audit_share": round(y, 5)})
        x = max(0.0, min(1.0, x + dt * dx))
        y = max(0.0, min(1.0, y + dt * dy))

    half = days // 2
    xs = [p["honest_share"] for p in traj[half:]]
    ys = [p["audit_share"] for p in traj[half:]]
    return {
        "benchmark_audit_share": round(p_star, 4),
        "benchmark_cheating_share": round(q_star, 4),
        "interior_exists": p_star < 1.0 and q_star < 1.0,
        "trajectory": traj,
        "late_honest_range": [round(min(xs), 4), round(max(xs), 4)],
        "late_audit_range": [round(min(ys), 4), round(max(ys), 4)],
        "policy_citations": [
            "Fedeli & Costarelli, Endogenous enforcement cycles, Economics of Governance 27:57 (2026)"
        ],
        "caveats": [
            "内点基准是周期中心而非稳定终点，不应解读为均衡收敛值",
            "这是群体层模型，与个体信用修复状态机同构但不等价",
            "参数来自理论示例，未用中国征管数据校准",
        ],
    }


def adoption_curve(
    t0: float = 60.0,
    k: float = 0.045,
    group: str = "small",
    horizon: int = 180,
) -> dict[str, Any]:
    """政策采纳 S 曲线：F(t)=1/(1+exp(−k(t−t₀)))。

    异质性通过分组扩散速度进入：k_g = k₀·exp(γ·edu_g + δ·income_g)。
    分组系数来自 NBER WP 35632 (2026) 的定性发现（弱势群体效应更小），
    数值是可调示意的先验，不是该论文的估计值。
    """
    group_factors = {"small": 0.65, "medium": 1.0, "large": 1.35}
    g = group if group in group_factors else "medium"
    kg = k * group_factors[g]
    t0 = float(t0)
    points = []
    for day in range(0, int(horizon) + 1, max(1, int(horizon) // 60)):
        f = 1.0 / (1.0 + math.exp(-kg * (day - t0)))
        points.append({"day": day, "adoption": round(f, 5)})
    return {
        "group": g,
        "k": round(kg, 5),
        "t0": t0,
        "t_half": round(t0, 2),
        "t_80": round(t0 + math.log(4.0) / kg, 2),
        "curve": points,
        "policy_citations": [
            "Holz et al., Taxpayer Behavior in the Age of AI, NBER WP 35632 (2026)：AI 助手使申诉率 +9.1pp，弱势群体效应更小"
        ],
        "caveats": [
            "分组系数为示意先验，不是论文估计值",
            "S 曲线描述扩散形态，不替代因果识别",
        ],
    }


def salience_probability(s: float, beta0: float = -1.0, beta1: float = 3.0) -> dict[str, Any]:
    """显著性 → 知晓概率：logistic(β₀ + β₁·s)。

    对应 M3 漏斗的「知晓率」层，参数需本地实验校准。
    """
    s = max(0.0, min(1.0, float(s)))
    z = beta0 + beta1 * s
    prob = 1.0 / (1.0 + math.exp(-z))
    return {
        "salience": round(s, 3),
        "probability": round(prob, 4),
        "z": round(z, 4),
        "policy_citations": [
            "Angeletos & Bayas-Erazo, Optimal Taxation with Rational Inattention, NBER WP 35741 (2026)"
        ],
        "caveats": ["β₀、β₁ 需本地 A/B 实验校准，当前为先验设定"],
    }


def refund_present_value(
    amount: float,
    age_years: float = 5.0,
    loss_status: bool = False,
    annual_rate: float = 0.06,
    years: int = 5,
) -> dict[str, Any]:
    """税收属性的已实现现值：逐期按实现风险率折现。

    PV = Σ_{j=0}^{n−1} amount·h·(1−h)^j / (1+r)^j
    h 由企业年龄与亏损状态决定（年轻/亏损企业实现更慢，见 NBER WP 35208）。
    """
    amount = max(0.0, float(amount))
    age = max(0.0, float(age_years))
    rate = max(0.0, float(annual_rate))
    base_hazard = 0.30 if loss_status else 0.65
    age_factor = min(1.0, 0.45 + 0.11 * age)
    h = max(0.05, min(0.95, base_hazard * age_factor))

    terms = []
    pv = 0.0
    for j in range(int(years)):
        realized = amount * h * (1.0 - h) ** j
        discounted = realized / (1.0 + rate) ** j
        pv += discounted
        terms.append({
            "year": j + 1,
            "realized": round(realized, 2),
            "discounted": round(discounted, 2),
        })

    return {
        "nominal_amount": round(amount, 2),
        "realization_hazard": round(h, 4),
        "present_value": round(pv, 2),
        "realization_ratio": round(pv / amount, 4) if amount else 0.0,
        "schedule": terms,
        "policy_citations": [
            "Pecoraro et al., Estimating the Present Value of R&D Tax Benefits, NBER WP 35208 (2026)"
        ],
        "caveats": [
            "风险率 h 为先验设定，论文的结果是「随亏损状态/年龄/规模显著变化」这一方向性结论",
            "未考虑投资收益与时间偏好的异质性",
        ],
    }


def fiscal_drag(income: float, growth: float = 0.05) -> dict[str, Any]:
    """财政拖累：名义收入增长在累进税率下自动抬高有效税率。"""
    income = max(0.0, float(income))
    growth = max(-0.5, min(1.0, float(growth)))
    next_income = income * (1.0 + growth)
    tax_before, rate_before = individual.tax_liability(income)
    tax_after, rate_after = individual.tax_liability(next_income)
    eff_before = tax_before / income if income else 0.0
    eff_after = tax_after / next_income if next_income else 0.0
    return {
        "income": round(income, 2),
        "next_income": round(next_income, 2),
        "tax_before": round(tax_before, 2),
        "tax_after": round(tax_after, 2),
        "effective_rate_before": round(eff_before, 5),
        "effective_rate_after": round(eff_after, 5),
        "marginal_rate_before": rate_before,
        "marginal_rate_after": rate_after,
        "drag": round(eff_after - eff_before, 5),
        "policy_citations": ["OECD Taxing Wages 2026"],
        "caveats": ["仅按年度综合所得税率表试算，未考虑地方附加与专项扣除的年度调整"],
    }


def complexity_fee(score: float, base: float, lam: float = 0.001) -> dict[str, Any]:
    """复杂度费（机制示意）：Fee = λ · PCI · 计税基础。

    这不是政策建议费率，只是把「复杂度有社会成本」这一理论变成可讨论的量。
    """
    score = max(0.0, min(100.0, float(score)))
    base = max(0.0, float(base))
    fee = lam * score * base
    return {
        "pci_score": round(score, 2),
        "base": round(base, 2),
        "lambda": lam,
        "fee": round(fee, 2),
        "policy_citations": [
            "Tax Complexity Index, European Accounting Review (100 国问卷)",
            "Taxing Complexity (SSRN, 2026)：复杂度稀释征管资源，提出 Pigouvian complexity fee",
        ],
        "caveats": [
            "λ 无中国校准数据，仅作机制示意，不作为费率建议",
            "PCI 七指标与人工评分相关 0.529，使用前请阅读 M1 的效度说明",
        ],
    }
