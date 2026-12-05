"""信用体检接口。全部为确定性计算，不调用模型。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body

from app.api.deps import Deps
from engine import credit as credit_engine
from engine import credit_impact
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/credit", tags=["credit"])


@router.post("/evaluate")
def evaluate(profile: EnterpriseProfile, deps: Deps) -> dict[str, Any]:
    return deps.credit.evaluate(profile).model_dump(mode="json")


@router.post("/impact")
def impact(profile: EnterpriseProfile) -> dict[str, Any]:
    """扣分项 → 预估福利影响（逐项可退税额差额）。确定性计算，不调用模型。"""
    return credit_impact.analyze(profile)


@router.get("/indicators")
def indicators() -> dict[str, Any]:
    """扣分指标 / 阻断评A情形 / 修复规则。供"行为预警"直接对照规则库展示。"""
    return credit_engine.indicators()


@router.post("/repair-preview")
def repair_preview(
    profile: EnterpriseProfile = Body(...),
    item_ids: list[str] = Body(default=["D03"]),
    days_elapsed: int = Body(default=3, ge=0),
) -> dict[str, Any]:
    return credit_engine.repair_preview(profile, item_ids, days_elapsed)
