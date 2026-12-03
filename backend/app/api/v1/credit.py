"""信用体检接口。全部为确定性计算，不调用模型。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body

from app.api.deps import Deps
from engine import credit as credit_engine
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/credit", tags=["credit"])


@router.post("/evaluate")
def evaluate(profile: EnterpriseProfile, deps: Deps) -> dict[str, Any]:
    return deps.credit.evaluate(profile).model_dump(mode="json")


@router.post("/repair-preview")
def repair_preview(
    profile: EnterpriseProfile = Body(...),
    item_ids: list[str] = Body(default=["D03"]),
    days_elapsed: int = Body(default=3, ge=0),
) -> dict[str, Any]:
    return credit_engine.repair_preview(profile, item_ids, days_elapsed)
