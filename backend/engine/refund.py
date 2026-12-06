"""留抵退税测算器。

规则依据：财政部 税务总局公告2025年第7号；征管事项见2025年第20号。
所有比例为硬性规则，不做任何"智能"估计。
"""

from __future__ import annotations

from datetime import date

from engine import time_window
from engine.models import (
    CreditGrade,
    EligibilityItem,
    EnterpriseProfile,
    Industry,
    RefundResult,
    TraceStep,
)
from engine.rules import load_rule_set

_RULE_SET = load_rule_set("refund")
_RULES = _RULE_SET.raw

# 行业分档、比例、门槛全部从 rules/refund_rules.json 读取。
# 引擎里再抄一份常数，政策一改就会两处漂移，而且测试只会锁住旧值。
_TIERS = {tier["id"]: tier for tier in _RULES["industry_tiers"]}
_INDUSTRY_TIER = {
    industry: tier["id"]
    for tier in _RULES["industry_tiers"]
    for industry in tier["industries"]
}
_ELIGIBILITY = {item["id"]: item for item in _RULES["eligibility"]}
_E5 = _ELIGIBILITY["E5"]

MIN_NEW_CREDIT = float(_E5["threshold"])
LARGE_THRESHOLD = float(_TIERS["T3"]["threshold"])


def _tier_for(industry: Industry) -> tuple[str, str, str]:
    """返回 (档位代码, 档位短标签, 档位说明)，全部来自规则库。"""
    tier = _TIERS[_INDUSTRY_TIER[industry.value]]
    return tier["id"], tier["name"], tier["note"]


def evaluate(
    profile: EnterpriseProfile,
    grade: CreditGrade,
    as_of: date | None = None,
) -> RefundResult:
    """测算退税资格与可退金额。grade 必须传入已推演的信用等级。

    as_of 是“提交申请”的日期；前 36 个月、2019-04-01 起等窗口都相对它计算。
    未提供事件日期时回退旧的布尔/次数字段，保持旧调用可用。
    """
    tier_id, tier_label, tier_desc = _tier_for(profile.industry)
    trace: list[str] = []
    trace_steps: list[TraceStep] = []
    blocks: list[str] = []
    checks: list[EligibilityItem] = []

    application_on = as_of or time_window.application_date(profile)
    fraud_in_window = time_window.fraud_in_lookback(profile, application_on)
    penalty_times = time_window.penalty_count_in_lookback(profile, application_on)
    immediate_refund = time_window.immediate_refund_since_cutoff(profile, application_on)

    # 资格校验：通过/不通过由规则库 expr 决定，引擎只负责组装上下文与文案。
    context = {
        "credit_grade": grade.value,
        "has_fraud_record": fraud_in_window,
        "tax_penalty_times": penalty_times,
        "enjoyed_immediate_refund": immediate_refund,
        "new_excess_credit": profile.new_excess_credit,
        "threshold": MIN_NEW_CREDIT,
    }
    details = {
        "E1": f"当前推演等级：{grade.value}",
        "E2": "存在相关记录" if fraud_in_window else "无记录",
        "E3": f"前36个月已处罚 {penalty_times} 次",
        "E4": "已享受" if immediate_refund else "未享受",
        "E5": f"新增留抵 {profile.new_excess_credit:,.2f} 元",
    }
    for eid in ("E1", "E2", "E3", "E4", "E5"):
        rule = _ELIGIBILITY[eid]
        passed = bool(_RULE_SET.expression(f"eligibility.{eid}").evaluate(context))
        checks.append(
            EligibilityItem(
                id=eid,
                name=rule["name"],
                passed=passed,
                condition=rule["condition"],
                detail=details[eid],
            )
        )
        trace_steps.append(
            TraceStep(
                label=f"{eid} {rule['name']}",
                value=passed,
                formula=rule.get("expr", rule["condition"]),
                clause=rule.get("clause", "7号公告"),
                rule_version=_RULE_SET.version,
                engine_function=f"refund.evaluate.eligibility.{eid}",
            )
        )

    by_id = {item.id: item for item in checks}
    if not by_id["E1"].passed:
        blocks.append(f"信用等级为{grade.value}级，不满足A/B级门槛")
    if not by_id["E2"].passed:
        blocks.append("存在骗取留抵退税、出口退税或虚开专票记录")
    if not by_id["E3"].passed:
        blocks.append("前36个月内因偷税被处罚两次及以上")
    if not by_id["E4"].passed:
        blocks.append("2019年4月1日起已享受即征即退、先征后返（退）")
    if not by_id["E5"].passed:
        blocks.append(f"新增留抵税额低于{MIN_NEW_CREDIT / 10000:.0f}万元门槛")

    # 金额计算
    refund = 0.0
    if not blocks:
        base = profile.new_excess_credit * profile.input_ratio
        trace.append(f"新增留抵税额 {profile.new_excess_credit:,.2f} 元 × 进项构成比例 {profile.input_ratio:.2%} = 可退基数 {base:,.2f} 元")
        trace_steps.append(
            TraceStep(
                label="可退基数",
                value=round(base, 2),
                formula="新增留抵税额 × 进项构成比例",
                clause="进项构成比例：七类凭证分子 / 全部已抵扣进项税额",
                rule_version=_RULE_SET.version,
                engine_function="refund.evaluate.base",
            )
        )
        if tier_id == "T1":
            ratio_new = float(_TIERS["T1"]["ratio_new"])
            refund = base * ratio_new
            trace.append(f"适用{tier_label}：可退金额 = 可退基数 × {ratio_new:.0%}")
        elif tier_id == "T2":
            ratio_new = float(_TIERS["T2"]["ratio_new"])
            refund = base * ratio_new
            trace.append(f"适用{tier_label}：可退金额 = 可退基数 × {ratio_new:.0%}")
        else:
            ratio_new = float(_TIERS["T3"]["ratio_new"])
            ratio_excess = float(_TIERS["T3"]["ratio_excess"])
            within = min(base, LARGE_THRESHOLD)
            excess = max(0.0, base - LARGE_THRESHOLD)
            refund = within * ratio_new + excess * ratio_excess
            trace.append(
                f"{LARGE_THRESHOLD / 100000000:.0f}亿元以内部分 {within:,.2f} × "
                f"{ratio_new:.0%} = {within * ratio_new:,.2f} 元"
            )
            if excess > 0:
                trace.append(
                    f"超过{LARGE_THRESHOLD / 100000000:.0f}亿元部分 {excess:,.2f} × "
                    f"{ratio_excess:.0%} = {excess * ratio_excess:,.2f} 元"
                )

    trace.append("可退金额需以主管税务机关最终核定为准")
    trace_steps.append(
        TraceStep(
            label="可退税额",
            value=round(refund, 2),
            formula="未进入金额计算（资格未通过）" if blocks else f"{tier_label}分档",
            clause="财政部 税务总局公告2025年第7号",
            rule_version=_RULE_SET.version,
            engine_function="refund.evaluate.amount",
        )
    )

    return RefundResult(
        eligible=not blocks,
        industry_tier=tier_label,
        refundable_amount=round(refund, 2),
        tier_description=tier_desc,
        eligibility=checks,
        blocked_reasons=blocks,
        calculation_trace=trace,
        trace_steps=trace_steps,
        policy_citations=[
            "财政部 税务总局公告2025年第7号《关于完善增值税期末留抵退税政策的公告》",
            "国家税务总局公告2025年第20号（征管事项）第三条：以申请时的信用级别确定",
            "进项构成比例：七类凭证分子 / 全部已抵扣进项税额",
        ],
        assumptions=[
            f"进项构成比例按 {profile.input_ratio:.0%} 计算，实际以申报表为准",
            f"资格时间窗按申请日 {application_on.isoformat()} 计算：前 36 个月 / 2019-04-01 起；未提供事件日期时回退整表字段",
            "未考虑存量留抵与增量留抵的进一步细分口径",
            "未考虑地方性配套规定",
        ],
    )
