"""扣分项的福利影响：把"扣了几分"翻译成"预计少拿多少钱"。

为什么单独成模块：业务侧一直把结果表述成"扣 3 分""扣 11 分"，企业没有体感。
但分数本身不是目的，分数背后卡的是退税资格（A/B 级门槛）。所以要做的是：

    对每一个扣分项，比较"有这一项"与"没有这一项"两种情形下的可退税额，
    差额就是这一项的**预估福利影响**。

三条纪律：
1. 不引入新口径。只调用 credit.evaluate 与 refund.evaluate，口径差异由原引擎负责。
2. 差额可以是 0——当等级没跨门槛时，扣分确实不损失退税。如实返回 0，不夸大。
3. 表述一律"预计/估算"，因为最终以主管税务机关核定为准。

局限（必须随结果一起展示）：只反映留抵退税这一项可计算福利，
社保欠缴连带影响的发票额度、银税互动贷款等无法量化，故不计入差额。
"""

from __future__ import annotations

from dataclasses import dataclass

from engine import credit as credit_engine
from engine import refund as refund_engine
from engine.models import CreditGrade, EnterpriseProfile, RefundResult


@dataclass(frozen=True)
class ItemImpact:
    """单个扣分项的影响。"""

    item_id: str
    name: str
    points: float
    grade_without: str
    grade_with: str
    grade_dropped: bool
    refund_without: float
    refund_with: float
    refund_delta: float  # 预计少获得的退税额（正数=损失）
    clause: str

    def to_dict(self) -> dict[str, object]:
        return {
            "item_id": self.item_id,
            "name": self.name,
            "points": round(self.points, 2),
            "grade_without": self.grade_without,
            "grade_with": self.grade_with,
            "grade_dropped": self.grade_dropped,
            "refund_without": round(self.refund_without, 2),
            "refund_with": round(self.refund_with, 2),
            "refund_delta": round(self.refund_delta, 2),
            "clause": self.clause,
        }


def _drop_item(profile: EnterpriseProfile, item_id: str) -> EnterpriseProfile:
    """返回一个"不含该项扣分"的档案副本。

    用 model_copy 而不是改原对象：引擎入参必须只读，避免调用方拿到被污染的对象。
    """
    kept = [d for d in profile.deductions if d.item_id != item_id]
    return profile.model_copy(update={"deductions": kept})


def _refund_of(profile: EnterpriseProfile) -> tuple[CreditGrade, RefundResult]:
    credit = credit_engine.evaluate(profile)
    refund = refund_engine.evaluate(profile, credit.grade)
    return credit.grade, refund


def analyze(profile: EnterpriseProfile) -> dict[str, object]:
    """逐项给出预估福利影响，按影响从大到小排序。"""
    base_grade, base_refund = _refund_of(profile)
    base_credit = credit_engine.evaluate(profile)

    impacts: list[ItemImpact] = []
    for detail in base_credit.deduction_details:
        without = _drop_item(profile, detail.item_id)
        grade_without, refund_without = _refund_of(without)
        impacts.append(
            ItemImpact(
                item_id=detail.item_id,
                name=detail.name,
                points=detail.points,
                grade_without=grade_without.value,
                grade_with=base_grade.value,
                grade_dropped=grade_without != base_grade,
                refund_without=refund_without.refundable_amount,
                refund_with=base_refund.refundable_amount,
                refund_delta=max(0.0, refund_without.refundable_amount - base_refund.refundable_amount),
                clause=detail.clause,
            )
        )

    impacts.sort(key=lambda i: (-i.refund_delta, -i.points))
    total_delta = sum(i.refund_delta for i in impacts)

    # 只对"当前因扣分而失去资格"的项给一句人话解释，避免堆砌
    blockers: list[str] = []
    for item in impacts:
        if item.refund_delta > 0:
            blockers.append(
                f"{item.name}：去掉这一项后预计等级为 {item.grade_without} 级，"
                f"当前为 {item.grade_with} 级，预计少获得留抵退税约 "
                f"{item.refund_delta / 10000:.2f} 万元。"
            )

    return {
        "current_grade": base_grade.value,
        "current_score": base_credit.final_score,
        "current_refund": round(base_refund.refundable_amount, 2),
        "items": [i.to_dict() for i in impacts],
        "total_estimated_loss": round(total_delta, 2),
        "blockers": blockers,
        "grade_thresholds": [
            {"grade": "A", "min_score": 90, "note": "可申请留抵退税"},
            {"grade": "B", "min_score": 70, "note": "可申请留抵退税"},
            {"grade": "M", "min_score": 70, "note": "新设企业，暂不满足退税信用条件"},
            {"grade": "C", "min_score": 40, "note": "不满足 A/B 级门槛，无法申请留抵退税"},
            {"grade": "D", "min_score": 0, "note": "不满足 A/B 级门槛，无法申请留抵退税"},
        ],
        "caveats": [
            "以上为按现行规则的**预计**影响，非确定结果；最终以主管税务机关核定为准。",
            "只量化了留抵退税这一项可计算福利；社保欠缴连带影响的发票额度、银税互动贷款未计入。",
            "假设其他条件不变，仅移除该项扣分；多项同时修复的效果不是单项之和（存在门槛跃迁）。",
        ],
    }
