"""B 端用工与治理引擎。

两个能力：
    disability_fund    残疾人就业保障金测算（分档减缴）
    capital_deadline   注册资本 5 年实缴倒计时
"""

from __future__ import annotations

from datetime import date
from typing import Any

from engine.rules import load_rule_set

RULE_SET = load_rule_set("employer")
RULES = RULE_SET.raw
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


CUTOFF_YEAR = 2024
STOCK_DEADLINE = date.fromisoformat(CAPITAL["deadline"])


def _five_year_range(year: int) -> tuple[date, date]:
    """只有成立年份时，返回 5 年期限的保守区间。

    没有月日就无法确定周年日，因此给一个区间：
    最早 1 月 1 日 + 5 年，最晚 12 月 31 日 + 5 年。
    倒计时用最早日，避免让用户误以为还有时间。
    """
    return date(year + 5, 1, 1), date(year + 5, 12, 31)


def _add_years(day: date, years: int) -> date:
    """加 N 年；2 月 29 日落在非闰年时收敛到 2 月 28 日。"""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def capital_deadline(
    registered_capital: float,
    paid_in: float = 0.0,
    established_year: int | None = None,
    as_of: date | None = None,
    established_on: date | None = None,
) -> dict[str, Any]:
    """注册资本 5 年实缴倒计时。

    两类企业不能共用一个截止日：
    - 2024-06-30 前设立的存量公司：2027-06-30 前把剩余认缴期限调整到 5 年内
      （这是“调整期限”，不等于当天必须全部实缴）；
    - 2024-07-01 后新设公司：自成立之日起 5 年内缴足。

    当前接口只有成立年份，没有月日，因此：
    - 2024 年成立的企业可能落在切点两侧，标 ambiguous 并给区间；
    - 新设企业的截止日给区间，倒计时取最早日，偏保守。
    """
    today = as_of or date.today()
    gap = max(0.0, float(registered_capital) - float(paid_in))

    if established_on is not None:
        # 有完整成立日期时不再估算：切点精确到 2024-06-30 / 2024-07-01。
        if established_on < date(2024, 7, 1):
            deadline = STOCK_DEADLINE
            kind = "adjust_existing_period"
            ambiguous = False
            deadline_range = [STOCK_DEADLINE.isoformat()]
            assumption = "按 2024-06-30 前设立的存量公司处理（已提供成立日期）"
            established_before_cutoff = True
        else:
            deadline = _add_years(established_on, 5)
            kind = "pay_in"
            ambiguous = False
            deadline_range = [deadline.isoformat()]
            assumption = f"自成立日 {established_on.isoformat()} 起 5 年内缴足（已提供成立日期）"
            established_before_cutoff = False
    elif established_year is None:
        # 没有成立年份时不能假装知道是新设还是存量；按存量口径给最紧的日期，
        # 同时明确标出这是假设，避免把 2027-06-30 当成所有企业的实缴日。
        deadline = STOCK_DEADLINE
        kind = "adjust_existing_period"
        ambiguous = True
        deadline_range = [STOCK_DEADLINE.isoformat()]
        assumption = "未提供成立年份，按 2024-06-30 前存量公司口径估算"
        established_before_cutoff = True
    elif established_year < CUTOFF_YEAR:
        deadline = STOCK_DEADLINE
        kind = "adjust_existing_period"
        ambiguous = False
        deadline_range = [STOCK_DEADLINE.isoformat()]
        assumption = "按 2024-06-30 前设立的存量公司处理"
        established_before_cutoff = True
    elif established_year == CUTOFF_YEAR:
        # 2024-06-30 前是存量，2024-07-01 后是新设，年份本身不足以判定。
        deadline = STOCK_DEADLINE
        kind = "ambiguous"
        ambiguous = True
        deadline_range = [STOCK_DEADLINE.isoformat(), date(2029, 12, 31).isoformat()]
        assumption = "2024 年成立需提供具体日期：6 月 30 日前按存量，7 月 1 日后按新设"
        established_before_cutoff = True
    else:
        earliest, latest = _five_year_range(established_year)
        deadline = earliest
        kind = "pay_in"
        ambiguous = True
        deadline_range = [earliest.isoformat(), latest.isoformat()]
        assumption = f"按 {established_year} 年成立估算 5 年期限；精确到日需补充成立日期"
        established_before_cutoff = False

    days_left = (deadline - today).days

    actions = [
        "核对章程剩余认缴期限，存量公司须在 2027-06-30 前调整至 5 年内",
        "新设公司自成立之日起 5 年内缴足；资金不足时评估减资",
        "减资需通知债权人并公告，可能触发股东个税；以注册资本为投标/资质门槛的行业先测算业务影响",
    ]

    return {
        "deadline": deadline.isoformat(),
        "deadline_kind": kind,
        "deadline_range": deadline_range,
        "ambiguous": ambiguous,
        "assumption": assumption,
        "days_left": days_left,
        "expired": days_left < 0,
        "registered_capital": round(float(registered_capital), 2),
        "paid_in": round(float(paid_in), 2),
        "gap": round(gap, 2),
        "gap_ratio": round(gap / registered_capital, 3) if registered_capital else 0.0,
        "established_before_cutoff": established_before_cutoff,
        "actions": actions,
        "policy_citations": [CAPITAL["clause"]],
        "caveats": [CAPITAL["risk_note"]]
        + (
            []
            if established_on is not None
            else ["只有成立年份时无法精确到日；2024 年成立的企业尤其需要补充月日。"]
        ),
    }
