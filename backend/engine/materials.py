"""备查材料清单：把"缺什么"和"为什么缺"对上。

原则：
1. 材料清单来自 rules/materials_rules.json（有文号依据），不在代码里硬写。
2. 是否适用由引擎结果决定——不符合资格时，要指出**缺的是哪一条**对应的材料。
3. 清单只列"通常需要"，并明确标注待人工核验；不承诺"交了就一定通过"。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from engine.models import CreditResult, EnterpriseProfile, RefundResult

_PATH = Path(__file__).resolve().parent.parent / "rules" / "materials_rules.json"
_RULES = json.loads(_PATH.read_text(encoding="utf-8"))

# 资格条件 → 需要补正的材料（与 refund_rules 的 E1–E5 一一对应）
_CONDITION_MATERIALS: dict[str, list[str]] = {
    "E1": ["RF-M3"],
    "E2": ["RF-M4"],
    "E3": ["RF-M4"],
    "E4": ["RF-M5"],
    "E5": ["RF-M1", "RF-M2"],
}


def sets() -> dict[str, Any]:
    """完整清单（供"材料与流程"页直接展示）。"""
    return {
        "meta": _RULES["meta"],
        "sets": _RULES["sets"],
        "general": _RULES["general"],
    }


def _set_payload(key: str, priority: str, reason: str) -> dict[str, Any]:
    block = _RULES["sets"][key]
    return {
        "key": key,
        "title": block["title"],
        "policy_ids": block["policy_ids"],
        "materials": block["materials"],
        "steps": block["steps"],
        "priority": priority,
        "reason": reason,
    }


def check(
    profile: EnterpriseProfile,
    credit: CreditResult,
    refund: RefundResult,
) -> dict[str, Any]:
    """按当前档案与推演结果，给出适用的材料清单与待补正项。"""
    applicable: list[dict[str, Any]] = []

    has_deduction = bool(credit.deduction_details)
    applicable.append(
        _set_payload(
            "credit",
            "high" if has_deduction else "normal",
            f"当前等级 {credit.grade.value}，{len(credit.deduction_details)} 项扣分需要纠正凭证"
            if has_deduction
            else f"当前等级 {credit.grade.value}，建议留存评价结果通知书备查",
        )
    )

    if profile.new_excess_credit > 0:
        applicable.append(
            _set_payload(
                "refund",
                "high" if not refund.eligible else "normal",
                "存在期末留抵且资格未全部满足，优先补正"
                if not refund.eligible
                else f"资格已满足，按{refund.industry_tier}口径准备申报材料",
            )
        )

    if profile.social_insurance_arrears > 0:
        applicable.append(
            _set_payload(
                "employer",
                "normal",
                "存在社保欠缴，同时影响信用等级与用工合规材料",
            )
        )

    # 逐条对照未通过的资格条件，指出缺哪份材料
    gaps: list[dict[str, Any]] = []
    mat_index = {
        m["id"]: m for block in _RULES["sets"].values() for m in block["materials"]
    }
    for item in refund.eligibility:
        if item.passed:
            continue
        ids = _CONDITION_MATERIALS.get(item.id, [])
        gaps.append(
            {
                "condition_id": item.id,
                "condition": item.name,
                "requirement": item.condition,
                "current": item.detail,
                "need_materials": [mat_index[i] for i in ids if i in mat_index],
                "advice": _advice_for(item.id),
            }
        )

    return {
        "applicable": applicable,
        "gaps": gaps,
        "gap_count": len(gaps),
        "common": _RULES["general"]["common"],
        "note": _RULES["general"]["note"],
        "review_status": _RULES["meta"]["review_status"],
        "verified_by": _RULES["meta"]["verified_by"],
    }


def _advice_for(condition_id: str) -> str:
    return {
        "E1": "先完成信用修复并取得 A/B 级，再提交退税申请；顺序颠倒会白跑一趟。",
        "E2": "存在骗税、虚开记录时属硬性排除，无法通过补材料解决。",
        "E3": "两次以上偷税处罚属硬性排除，需以主管机关认定为准。",
        "E4": "已享受即征即退、先征后返（退）的，不能同时申请留抵退税。",
        "E5": "新增留抵不足 50 万元的，先核对申报表留抵数据，再判断是否具备门槛。",
    }.get(condition_id, "")
