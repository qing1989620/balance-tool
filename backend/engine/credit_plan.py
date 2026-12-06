"""信用状态的时点决策模型（M2）。

把"什么时候补缴、什么时候申请退税"建成有限期决策问题：
    状态 = (信用等级, 得分)，随"整体守信修复"逐月变化
    动作 = 在第 d 天补缴、在第 k 天申请
    收益 = 退税额 - 补缴本金 - 资金占用成本 + 高等级溢价

状态空间很小，直接枚举即可得精确最优解，不需要近似算法。

一个反直觉但重要的结论：在"只退留抵"的目标下，最优申请日通常就是修复完成日。
因为退税额只卡 A/B 门槛，B 级已经够；等待只会增加资金占用，不会增加退税额。
只有当高等级本身带来额外收益（如银税互动授信）时，"等一等"才成立。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from engine import credit as credit_engine
from engine import refund as refund_engine
from engine.models import CreditGrade, EnterpriseProfile

INTEGRITY_BONUS_PER_MONTH = 1.0
INTEGRITY_BONUS_CAP = 11.0
REPAIR_SETTLE_DAYS = 3


@dataclass
class PlanPoint:
    apply_day: int
    score: float
    grade: str
    refundable: float
    capital_cost: float
    net: float
    eligible: bool
    application_on: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "apply_day": self.apply_day,
            "application_on": self.application_on,
            "score": round(self.score, 1),
            "grade": self.grade,
            "refundable": round(self.refundable, 2),
            "capital_cost": round(self.capital_cost, 2),
            "net": round(self.net, 2),
            "eligible": self.eligible,
        }


def _without_social_arrears(profile: EnterpriseProfile) -> EnterpriseProfile:
    from copy import deepcopy

    repaired = deepcopy(profile)
    repaired.deductions = [d for d in repaired.deductions if d.item_id != "D03"]
    return repaired


def plan(
    profile: EnterpriseProfile,
    pay_day: int = 0,
    horizon_days: int = 180,
    capital_rate: float = 0.06,
    grade_premium_a: float = 0.0,
    as_of: date | None = None,
) -> dict[str, Any]:
    """给定补缴日，枚举申请日，返回收益曲线与最优解。

    capital_rate: 资金年化成本，用于计算补缴款被占用的代价。
    grade_premium_a: A 级相对 B 级的额外年化收益（银税互动、发票额度等），默认 0。
    as_of: 补缴决策的基准日；每个申请日 = as_of + day，用于滚动资格窗口。
    """
    if profile.social_insurance_arrears <= 0:
        return {
            "available": False,
            "reason": "无社保欠缴，无需补缴决策",
            "curve": [],
            "best": None,
        }

    base_day = as_of or date.today()
    repaired = _without_social_arrears(profile)
    base = credit_engine.evaluate(repaired)
    arrears = profile.social_insurance_arrears
    earliest = pay_day + REPAIR_SETTLE_DAYS

    curve: list[PlanPoint] = []
    for day in range(earliest, horizon_days + 1):
        gap = day - earliest
        bonus = min(INTEGRITY_BONUS_CAP, (gap // 30) * INTEGRITY_BONUS_PER_MONTH)
        result = credit_engine.evaluate(repaired, extra_score=bonus)
        application_on = base_day + timedelta(days=day)
        refund_result = refund_engine.evaluate(repaired, result.grade, as_of=application_on)

        # 资金占用：从补缴日到退税款到账，按年化利率折算
        capital_cost = arrears * capital_rate * (day - pay_day) / 365.0
        premium = grade_premium_a * (day - pay_day) / 365.0 if result.grade == CreditGrade.A else 0.0

        net = refund_result.refundable_amount - arrears - capital_cost + premium
        curve.append(
            PlanPoint(
                apply_day=day,
                score=result.final_score,
                grade=result.grade.value,
                refundable=refund_result.refundable_amount,
                capital_cost=capital_cost,
                net=net,
                eligible=refund_result.eligible,
                application_on=application_on.isoformat(),
            )
        )

    feasible = [p for p in curve if p.eligible]
    best = max(feasible, key=lambda p: p.net) if feasible else None

    # 可行窗口：净收益为正的连续区间
    positive = [p for p in curve if p.net > 0]
    window = (
        {"start_day": positive[0].apply_day, "end_day": positive[-1].apply_day, "days": len(positive)}
        if positive
        else None
    )

    # 等级跃迁点：用于解释"为什么等到某一天"
    transitions: list[dict[str, Any]] = []
    prev_grade = None
    for p in curve:
        if p.grade != prev_grade:
            transitions.append({"day": p.apply_day, "grade": p.grade, "score": round(p.score, 1)})
            prev_grade = p.grade

    return {
        "available": True,
        "as_of": base_day.isoformat(),
        "pay_day": pay_day,
        "horizon_days": horizon_days,
        "base_score_after_repair": round(base.final_score, 1),
        "base_grade_after_repair": base.grade.value,
        "curve": [p.to_dict() for p in curve],
        "best": best.to_dict() if best else None,
        "window": window,
        "transitions": transitions,
        "assumptions": [
            f"补缴后 {REPAIR_SETTLE_DAYS} 日内完成纠正，扣分按 100% 修复",
            "整体守信修复按连续无失信每满 30 天加 1 分，上限 11 分",
            f"资金年化成本按 {capital_rate:.1%} 计算，仅计补缴本金占用",
            "退税额只取决于申请时的信用等级，不考虑额度与批次限制",
            f"每个申请日 = {base_day.isoformat()} + day；资格事件按申请日滚动计算",
        ],
        "policy_citations": [
            "国家税务总局公告 2025 年第 12 号：修复标准与整体守信修复",
            "财政部 税务总局公告 2025 年第 7 号：留抵退税分档",
            "国家税务总局公告 2025 年第 20 号：以申请时信用级别确定资格",
        ],
    }


def compare_pay_days(
    profile: EnterpriseProfile,
    pay_days: list[int] | None = None,
    horizon_days: int = 180,
    capital_rate: float = 0.06,
    as_of: date | None = None,
) -> dict[str, Any]:
    """对比不同补缴日的净收益，回答"早补还是晚补"。"""
    days = pay_days or [0, 15, 30, 60, 90]
    rows = []
    for d in days:
        result = plan(
            profile,
            pay_day=d,
            horizon_days=horizon_days,
            capital_rate=capital_rate,
            as_of=as_of,
        )
        if not result["available"]:
            continue
        best = result["best"]
        rows.append(
            {
                "pay_day": d,
                "best_apply_day": best["apply_day"] if best else None,
                "best_net": best["net"] if best else None,
                "best_grade": best["grade"] if best else None,
            }
        )
    rows.sort(key=lambda r: (r["best_net"] is None, -(r["best_net"] or 0)))
    return {
        "rows": rows,
        "recommendation": rows[0] if rows else None,
        "note": "补缴越晚，资金占用越少，但修复完成越晚，可能错过申请窗口。",
    }
