"""B 端用工与治理引擎。

两个能力：
    disability_fund    残疾人就业保障金测算（分档减缴）
    capital_deadline   注册资本 5 年实缴倒计时
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "employer_rules.json"
RULES = json.loads(_RULES_PATH.read_text(encoding="utf-8"))
FUND = RULES["disability_fund"]
CAPITAL = RULES["capital_contribution"]


def disability_fund(
    employees: int,
    avg_wage: float,
    disabled_count: int = 0,
    required_ratio: float = 0.015,
) -> dict[str, Any]:
    """残保金：应缴额 = 年均工资 × 差额人数 × 分档比例。"""
    employees = max(0, int(employees))
    disabled_count = max(0, int(disabled_count))
    avg_wage = max(0.0, float(avg_wage))

    if employees <= FUND["exempt_below_employees"]:
        return {
            "payable": 0.0,
            "exempt": True,
            "reason": f"在职职工 {employees} 人，不超过 {FUND['exempt_below_employees']} 人，免征",
            "policy_citations": [FUND["clause"]],
        }

    required = employees * required_ratio
    gap = max(0.0, required - disabled_count)
    actual_ratio = disabled_count / employees if employees else 0.0

    if gap <= 0:
        return {
            "payable": 0.0,
            "exempt": True,
            "reason": "已达标，无需缴纳",
            "actual_ratio": round(actual_ratio, 4),
            "policy_citations": [FUND["clause"]],
        }

    base = avg_wage * gap
    pay_ratio = 0.5 if actual_ratio >= 0.01 else 0.9
    tier = "达标 1% 以上，按 50% 缴纳" if pay_ratio == 0.5 else "低于 1%，按 90% 缴纳"

    return {
        "payable": round(base * pay_ratio, 2),
        "exempt": False,
        "employees": employees,
        "required_ratio": required_ratio,
        "required_heads": round(required, 2),
        "disabled_count": disabled_count,
        "gap": round(gap, 2),
        "actual_ratio": round(actual_ratio, 4),
        "base_amount": round(base, 2),
        "pay_ratio": pay_ratio,
        "tier": tier,
        "full_amount": round(base, 2),
        "saving_vs_full": round(base * (1 - pay_ratio), 2),
        "policy_citations": [FUND["clause"]],
        "caveats": [
            "比例按 1.5% 计算，各省可能不同，以属地规定为准",
            f"分档减缴政策执行至 {FUND['effective_to']}，到期若不再延续，缴费额将跳升",
            "缴费基数为上年在职职工年平均工资，实际以申报口径为准",
        ],
    }


def capital_deadline(
    registered_capital: float,
    paid_in: float = 0.0,
    established_year: int | None = None,
    as_of: date | None = None,
) -> dict[str, Any]:
    """注册资本 5 年实缴倒计时。"""
    today = as_of or date.today()
    deadline = date.fromisoformat(CAPITAL["deadline"])
    days_left = (deadline - today).days
    gap = max(0.0, float(registered_capital) - float(paid_in))

    return {
        "deadline": CAPITAL["deadline"],
        "days_left": days_left,
        "expired": days_left < 0,
        "registered_capital": round(float(registered_capital), 2),
        "paid_in": round(float(paid_in), 2),
        "gap": round(gap, 2),
        "gap_ratio": round(gap / registered_capital, 3) if registered_capital else 0.0,
        "established_before_cutoff": (established_year or 2024) < 2024
        or ((established_year or 2024) == 2024),
        "actions": [
            "核对章程剩余认缴期限，2027-07-01 起不得超过 5 年",
            "资金不足时评估减资：需通知债权人并公告，可能触发股东个税",
            "以注册资本作为投标或资质门槛的行业，减资前先测算业务影响",
        ],
        "policy_citations": [CAPITAL["clause"]],
        "caveats": [CAPITAL["risk_note"]],
    }
