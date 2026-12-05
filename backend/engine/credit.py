"""信用评分推演器。

纯函数式规则计算：不访问网络、不调用大模型、不读写数据库。
输入 EnterpriseProfile，输出 CreditResult，结果可逐项复算。
"""

from __future__ import annotations

import json
from pathlib import Path

from engine.models import (
    CreditGrade,
    CreditResult,
    DeductionDetail,
    EnterpriseProfile,
)

_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "credit_rules.json"
_RULES = json.loads(_RULES_PATH.read_text(encoding="utf-8"))

_START_SCORES = {item["id"]: item for item in _RULES["start_scores"]}
_DEDUCTIONS = {item["id"]: item for item in _RULES["deduction_items"]}

GRADE_ORDER = {CreditGrade.A: 5, CreditGrade.B: 4, CreditGrade.M: 3, CreditGrade.C: 2, CreditGrade.D: 1}


def _resolve_grade(score: float, profile: EnterpriseProfile, blocks_a: list[str]) -> CreditGrade:
    if profile.has_direct_d:
        return CreditGrade.D
    if score < 40:
        return CreditGrade.D
    if score < 70:
        return CreditGrade.C
    if score < 90:
        return CreditGrade.B
    # >= 90
    if blocks_a:
        return CreditGrade.B
    return CreditGrade.A


def _collect_blocks(profile: EnterpriseProfile) -> list[str]:
    blocks: list[str] = []
    if profile.established_years < 3:
        blocks.append("实际生产经营期不满3年")
    if profile.prior_grade == CreditGrade.D:
        blocks.append("上一评价年度信用评价结果为D级")
    if profile.zero_declaration_months >= 3 and profile.zero_declaration_reason == "非正常":
        blocks.append("非正常原因导致增值税连续3个月或累计6个月应纳税额为0")
    if not profile.can_account_accurately:
        blocks.append("不能按国家统一会计制度设置账簿、无法准确核算")
    return blocks


def evaluate(profile: EnterpriseProfile, extra_score: float = 0.0) -> CreditResult:
    """推演信用得分与等级。

    extra_score 用于注入"整体守信修复"等加分，默认 0，保持向后兼容。
    """
    start = _START_SCORES[profile.start_score_tier]["score"]

    details: list[DeductionDetail] = []
    total = 0.0
    for d in profile.deductions:
        rule = _DEDUCTIONS.get(d.item_id)
        if rule is None:
            continue
        if rule["unit"] == "月":
            points = rule["deduct"] * d.months
        else:
            points = rule["deduct"] * d.times
        if points <= 0:
            continue
        total += points
        details.append(
            DeductionDetail(
                item_id=rule["id"],
                name=rule["name"],
                deduct=rule["deduct"],
                months=d.months,
                times=d.times,
                points=round(points, 2),
                clause=rule["clause"],
            )
        )

    raw = start - total
    final = max(0.0, min(100.0, raw + extra_score))
    notes: list[str] = []

    # 社保欠缴同时影响开票额度与退税资格，这里显式提示耦合
    if any(d.item_id == "D03" for d in profile.deductions):
        notes.append("存在社保欠缴扣分：除影响信用等级外，还将连带影响发票额度、留抵退税资格与银税互动贷款。")

    blocks = _collect_blocks(profile)
    if blocks:
        notes.append("存在不能评为A级的情形：" + "；".join(blocks))

    grade = _resolve_grade(final, profile, blocks)

    # M级：新设或评价年度内无生产经营业务收入且得分70以上
    if (
        grade in (CreditGrade.A, CreditGrade.B)
        and profile.established_years < 3
        and final >= 70
    ):
        grade = CreditGrade.M

    citations = [
        "国家税务总局公告2025年第12号《纳税缴费信用管理办法》",
        "评价指标：起评分三档、扣分按月计算",
        "第十八条：不得评为A级的四种情形",
    ]

    return CreditResult(
        start_score=start,
        total_deduction=round(total, 2),
        raw_score=round(raw, 2),
        final_score=round(final, 2),
        grade=grade,
        deduction_details=details,
        blocks_a=blocks,
        notes=notes,
        policy_citations=citations,
    )


def repair_preview(profile: EnterpriseProfile, item_ids: list[str], days_elapsed: int = 3) -> dict:
    """模拟修复指定扣分项后的得分变化。

    days_elapsed 决定修复比例：3日内100%，30日内80%，超过30日60%。
    """
    if days_elapsed <= 3:
        ratio, rule_name = 1.0, "3日内纠正，按100%修复"
    elif days_elapsed <= 30:
        ratio, rule_name = 0.8, "30日内纠正，按80%修复"
    else:
        ratio, rule_name = 0.6, "超过30日纠正，按60%修复"

    base = evaluate(profile)
    restored = 0.0
    for detail in base.deduction_details:
        if detail.item_id in item_ids:
            restored += detail.points * ratio

    # 整体守信修复：每多1个月+1分，上限11分
    new_score = min(100.0, base.final_score + restored)
    return {
        "before_score": base.final_score,
        "before_grade": base.grade.value,
        "after_score": round(new_score, 2),
        "restored_points": round(restored, 2),
        "rule": rule_name,
        "ratio": ratio,
        "note": "整体守信修复另可按连续无失信月份每月+1分，上限11分，需人工复核确认适用性。",
    }


def indicators() -> dict:
    """把规则库里的扣分指标、阻断评 A 情形、修复规则原样吐给前端。

    为什么不让前端写死一份：扣分指标与修复比例是政策口径，
    两处各写一份必然漂移。前端只负责展示，口径以 JSON 为唯一来源。
    """
    return {
        "meta": _RULES.get("meta", {}),
        "items": [
            {
                "id": item["id"],
                "name": item["name"],
                "deduct": item["deduct"],
                "unit": item["unit"],
                "clause": item.get("clause", ""),
                "note": item.get("note", ""),
            }
            for item in _RULES.get("deduction_items", [])
        ],
        "no_a_conditions": _RULES.get("no_a_conditions", []),
        "repair_rules": _RULES.get("repair_rules", []),
        "review_timeline": _RULES.get("review_timeline", {}),
    }
