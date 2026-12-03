"""政策问答接口。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from agents import tax_qa
from app.api.deps import Deps
from app.schemas.requests import QARequest

router = APIRouter(prefix="/qa", tags=["qa"])


@router.post("/ask")
def ask(req: QARequest, deps: Deps) -> dict[str, Any]:
    try:
        return tax_qa.answer(deps, req.question).model_dump(mode="json")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"问答失败：{exc}") from exc
