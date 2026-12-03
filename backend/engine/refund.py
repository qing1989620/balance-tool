"""留抵退税测算器。

规则依据：财政部 税务总局公告2025年第7号；征管事项见2025年第20号。
所有比例为硬性规则，不做任何"智能"估计。
"""

from __future__ import annotations

import json
from pathlib import Path

from engine.models import (
    CreditGrade,
    EligibilityItem,
    EnterpriseProfile,
    Industry,
    RefundResult,
)

_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "refund_rules.json"
_RULES = json.loads(_RULES_PATH.read_text(encoding="utf-8"))

_FULL_REFUND = {
    Industry.MANUFACTURING,
    Industry.SCI_TECH,
    Industry.SOFTWARE,
    Industry.ECOLOGY,
}

MIN_NEW_CREDIT = 500_000.0
LARGE_THRESHOLD = 100_000_000.0


def _tier_for(industry: Industry) -> tuple[str, str, str]:
    """返回 (档位代码, 档位短标签, 档位说明)。"""
    if industry in _FULL_REFUND:
        return "T1", "全额退还", "四个重点行业，可按月申请全额退还期末留抵税额"
    if industry == Industry.REAL_ESTATE:
        return "T2", "房地产 60%", "房地产开发经营业，仅退还与2019年3月31日相比新增留抵税额的60%"
    return "T3", "其他行业分档", "其他行业，新增留抵1亿元以内部分退60%，超过部分退30%"


def evaluate(profile: EnterpriseProfile, grade: CreditGrade) -> RefundResult:
    """测算退税资格与可退金额。grade 必须传入已推演的信用等级。"""
    tier_id, tier_label, tier_desc = _tier_for(profile.industry)
    trace: list[str] = []
    blocks: list[str] = []
    checks: list[EligibilityItem] = []

    # 资格校验
    credit_ok = grade in (CreditGrade.A, CreditGrade.B)
    checks.append(
        EligibilityItem(
            id="E1",
            name="信用等级",
            passed=credit_ok,
            condition="纳税缴费信用级别为A级或B级",
            detail=f"当前推演等级：{grade.value}",
        )
    )
    if not credit_ok:
        blocks.append(f"信用等级为{grade.value}级，不满足A/B级门槛")

    fraud_ok = not profile.has_fraud_record
    checks.append(
        EligibilityItem(
            id="E2", name="无骗税虚开记录", passed=fraud_ok,
            condition="前36个月未发生骗取留抵退税、骗取出口退税、虚开专票",
            detail="无记录" if fraud_ok else "存在相关记录",
        )
    )
    if not fraud_ok:
        blocks.append("存在骗取留抵退税、出口退税或虚开专票记录")

    penalty_ok = profile.tax_penalty_times < 2
    checks.append(
        EligibilityItem(
            id="E3", name="偷税处罚次数", passed=penalty_ok,
            condition="前36个月未因偷税被处罚两次及以上",
            detail=f"已处罚 {profile.tax_penalty_times} 次",
        )
    )
    if not penalty_ok:
        blocks.append("前36个月内因偷税被处罚两次及以上")

    immediate_ok = not profile.enjoyed_immediate_refund
    checks.append(
        EligibilityItem(
            id="E4", name="未享受即征即退", passed=immediate_ok,
            condition="2019年4月1日起未享受即征即退、先征后返（退）",
            detail="未享受" if immediate_ok else "已享受",
        )
    )
    if not immediate_ok:
        blocks.append("2019年4月1日起已享受即征即退、先征后返（退）")

    amount_ok = profile.new_excess_credit >= MIN_NEW_CREDIT
    checks.append(
        EligibilityItem(
            id="E5", name="新增留抵门槛", passed=amount_ok,
            condition="新增留抵税额不低于50万元",
            detail=f"新增留抵 {profile.new_excess_credit:,.2f} 元",
        )
    )
    if not amount_ok:
        blocks.append("新增留抵税额低于50万元门槛")

    # 金额计算
    refund = 0.0
    if not blocks:
        base = profile.new_excess_credit * profile.input_ratio
        trace.append(f"新增留抵税额 {profile.new_excess_credit:,.2f} 元 × 进项构成比例 {profile.input_ratio:.2%} = 可退基数 {base:,.2f} 元")
        if tier_id == "T1":
            refund = base
            trace.append("适用四行业全额退还：可退金额 = 可退基数")
        elif tier_id == "T2":
            refund = base * 0.6
            trace.append("适用房地产60%：可退金额 = 可退基数 × 60%")
        else:
            within = min(base, LARGE_THRESHOLD)
            excess = max(0.0, base - LARGE_THRESHOLD)
            refund = within * 0.6 + excess * 0.3
            trace.append(f"1亿元以内部分 {within:,.2f} × 60% = {within * 0.6:,.2f} 元")
            if excess > 0:
                trace.append(f"超过1亿元部分 {excess:,.2f} × 30% = {excess * 0.3:,.2f} 元")

    trace.append("可退金额需以主管税务机关最终核定为准")

    return RefundResult(
        eligible=not blocks,
        industry_tier=tier_label,
        refundable_amount=round(refund, 2),
        tier_description=tier_desc,
        eligibility=checks,
        blocked_reasons=blocks,
        calculation_trace=trace,
        policy_citations=[
            "财政部 税务总局公告2025年第7号《关于完善增值税期末留抵退税政策的公告》",
            "国家税务总局公告2025年第20号（征管事项）第三条：以申请时的信用级别确定",
            "进项构成比例：七类凭证分子 / 全部已抵扣进项税额",
        ],
        assumptions=[
            f"进项构成比例按 {profile.input_ratio:.0%} 计算，实际以申报表为准",
            "未考虑存量留抵与增量留抵的进一步细分口径",
            "未考虑地方性配套规定",
        ],
    )
