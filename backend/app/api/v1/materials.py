"""备查材料与申报流程。

清单来自 rules/materials_rules.json（带文号依据，标注待人工核验）；
"缺哪份材料"由引擎的资格校验结果反推，不是另一套规则。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from engine import credit as credit_engine
from engine import materials as materials_engine
from engine import refund as refund_engine
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/materials", tags=["materials"])


@router.get("/sets")
def sets() -> dict[str, Any]:
    """四套规则对应的完整清单，供“材料与流程”页翻阅。"""
    return materials_engine.sets()


@router.post("/check")
def check(profile: EnterpriseProfile) -> dict[str, Any]:
    credit = credit_engine.evaluate(profile)
    refund = refund_engine.evaluate(profile, credit.grade)
    return materials_engine.check(profile, credit, refund)
