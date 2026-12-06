"""联合决策推演器（本项目核心）。

回答的问题不是"我能退多少税"，而是：
    在资金有限时，先补缴社保修复信用、还是先申请退税、还是等下一个时点，
    哪条路径的净现金流最大？

三条路径：
    P0 直接申请：不修复，按当前等级申请
    P1 即时修复：补缴欠费 → 3日内纠正 → 立即申请（15个工作日审核）
    P2 稳妥修复：补缴欠费 → 等待整体守信修复加分 → 下月申请

所有金额与分数均由确定性引擎计算，不含任何模型估计。
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, timedelta

from engine import credit as credit_engine
from engine import refund as refund_engine
from engine.models import (
    CreditGrade,
    DecisionResult,
    PathOption,
    EnterpriseProfile,
)

# 修复受理与审核周期（工作日）
REPAIR_REVIEW_DAYS = 15
# 整体守信修复每月加分
INTEGRITY_BONUS_PER_MONTH = 1.0
INTEGRITY_BONUS_CAP = 11.0


def _apply_social_repair(profile: EnterpriseProfile) -> tuple[EnterpriseProfile, float]:
    """补缴社保后，移除社保扣分项，返回新档案与补缴成本。"""
    repaired = deepcopy(profile)
    repaired.deductions = [d for d in repaired.deductions if d.item_id != "D03"]
    cost = profile.social_insurance_arrears
    return repaired, cost


def _evaluate_with_integrity(
    profile: EnterpriseProfile, months: int
) -> tuple[object, float, CreditGrade]:
    """在基础评分上叠加整体守信修复加分，并重新判定等级。

    返回 (基础结果, 加分后得分, 加分后等级)。
    不修改传入的 profile，避免隐式状态。
    """
    from engine.credit import _resolve_grade  # noqa: PLC0415

    base = credit_engine.evaluate(profile)
    bonus = min(months * INTEGRITY_BONUS_PER_MONTH, INTEGRITY_BONUS_CAP)
    new_score = min(100.0, base.final_score + bonus)
    new_grade = _resolve_grade(new_score, profile, base.blocks_a)
    if (
        new_grade in (CreditGrade.A, CreditGrade.B)
        and profile.established_years < 3
        and new_score >= 70
    ):
        new_grade = CreditGrade.M
    return base, new_score, new_grade


def simulate(profile: EnterpriseProfile, as_of: date | None = None) -> DecisionResult:
    """生成三条路径并给出推荐。

    as_of 是决策基准日；三条路径的申请日不同，资格时间窗要按各自申请日算。
    不传时用今天，保持旧调用不变。
    """
    today = as_of or date.today()
    baseline = credit_engine.evaluate(profile)
    refund_now = refund_engine.evaluate(profile, baseline.grade, as_of=today)

    paths: list[PathOption] = []

    # ---- P0：不修复，直接申请 ----
    paths.append(
        PathOption(
            id="P0",
            name="直接申请（不修复）",
            actions=["按当前信用等级提交留抵退税申请"],
            cost=0.0,
            refund=refund_now.refundable_amount,
            net_cash=round(refund_now.refundable_amount, 2),
            final_grade=baseline.grade,
            feasible=refund_now.eligible,
            timeline_days=REPAIR_REVIEW_DAYS,
            notes=[] if refund_now.eligible else list(refund_now.blocked_reasons),
        )
    )

    # ---- P1：即时补缴，立即申请 ----
    repaired, cost = _apply_social_repair(profile)
    grade_p1 = credit_engine.evaluate(repaired)
    refund_p1 = refund_engine.evaluate(
        repaired,
        grade_p1.grade,
        as_of=today + timedelta(days=REPAIR_REVIEW_DAYS + 1),
    )
    paths.append(
        PathOption(
            id="P1",
            name="补缴后立即申请",
            actions=[
                f"补缴社保欠费 {cost:,.2f} 元",
                "3日内完成纠正并留存凭证",
                f"等待修复审核（约{REPAIR_REVIEW_DAYS}个工作日）",
                "提交留抵退税申请",
            ],
            cost=round(cost, 2),
            refund=refund_p1.refundable_amount,
            net_cash=round(refund_p1.refundable_amount - cost, 2),
            final_grade=grade_p1.grade,
            feasible=refund_p1.eligible,
            timeline_days=REPAIR_REVIEW_DAYS + 1,
            notes=[] if refund_p1.eligible else list(refund_p1.blocked_reasons),
        )
    )

    # ---- P2：补缴 + 整体守信修复，下月申请 ----
    repaired2, cost2 = _apply_social_repair(profile)
    base2, score2, grade2 = _evaluate_with_integrity(repaired2, months=1)
    refund_p2 = refund_engine.evaluate(
        repaired2,
        grade2,
        as_of=today + timedelta(days=REPAIR_REVIEW_DAYS + 30),
    )
    paths.append(
        PathOption(
            id="P2",
            name="补缴并等待守信加分后申请",
            actions=[
                f"补缴社保欠费 {cost2:,.2f} 元",
                "维持连续无新增失信记录 1 个月",
                f"获得整体守信修复加分（+{INTEGRITY_BONUS_PER_MONTH:.0f}分，上限{INTEGRITY_BONUS_CAP:.0f}分）",
                "次月提交留抵退税申请",
            ],
            cost=round(cost2, 2),
            refund=refund_p2.refundable_amount,
            net_cash=round(refund_p2.refundable_amount - cost2, 2),
            final_grade=grade2,
            feasible=refund_p2.eligible,
            timeline_days=REPAIR_REVIEW_DAYS + 30,
            notes=(
                [] if refund_p2.eligible else list(refund_p2.blocked_reasons)
            ) + [f"推演得分由 {base2.final_score:.1f} 提升至 {score2:.1f}"],
        )
    )

    feasible = [p for p in paths if p.feasible]
    best = max(feasible, key=lambda p: p.net_cash) if feasible else None

    if best is None:
        summary = "三条路径均不满足退税资格，建议先处理信用阻断项，再重新推演。"
    elif best.net_cash <= 0:
        summary = (
            f"当前最优路径为「{best.name}」，但净现金流为 {best.net_cash:,.2f} 元，"
            "补缴成本高于可退税额，需重新评估是否值得为退税补缴。"
        )
    else:
        summary = (
            f"当前最优路径为「{best.name}」：投入 {best.cost:,.2f} 元，"
            f"可退 {best.refund:,.2f} 元，净现金流 {best.net_cash:,.2f} 元，"
            f"信用等级变为 {best.final_grade.value} 级。"
        )

    return DecisionResult(
        baseline=baseline,
        refund_without_repair=refund_now,
        paths=paths,
        recommended_path_id=best.id if best else None,
        summary=summary,
        policy_citations=[
            "国家税务总局公告2025年第12号：信用评价与修复规则",
            "财政部 税务总局公告2025年第7号：留抵退税分档规则",
            "国家税务总局公告2025年第20号：以申请时信用级别确定资格",
        ],
        assumptions=[
            "补缴金额仅计欠缴本金，未计滞纳金与罚款",
            "未考虑补缴对当期现金流的其他连带影响",
            "整体守信修复加分按每月+1分简化推算，实际上限为年度扣分分值且不超过11分",
            "审核周期按15个工作日估计，实际以主管税务机关为准",
        ],
    )
