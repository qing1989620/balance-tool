"""留抵退税测算接口。"""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter

from app.api.deps import Deps
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/refund", tags=["refund"])


@router.post("/evaluate")
def evaluate(
    profile: EnterpriseProfile,
    deps: Deps,
    as_of: date | None = None,
) -> dict[str, Any]:
    grade = deps.credit.evaluate(profile).grade
    return deps.refund.evaluate(profile, grade, as_of=as_of).model_dump(mode="json")
