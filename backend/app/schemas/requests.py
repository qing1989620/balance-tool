"""请求体模型。

领域模型（EnterpriseProfile 等）复用 engine.models，避免两套字段漂移。
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field


class QARequest(BaseModel):
    question: str = Field(min_length=1, max_length=8000)
    file_ids: list[Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]] = Field(
        default_factory=list, max_length=5
    )
    session_id: str | None = Field(default=None, min_length=1, max_length=32)
    message_id: str | None = Field(default=None, max_length=32)
    mode: Literal["auto", "credit", "repair", "refund", "paths", "policy"] = "auto"
    facts: dict[str, Annotated[str, Field(max_length=32)]] | None = Field(
        default=None, max_length=40
    )
    confirm: bool = False


class RepairPreviewRequest(BaseModel):
    profile: dict = Field(
        description="企业档案，字段同 engine.models.EnterpriseProfile"
    )
    item_ids: list[str] = Field(default=["D03"])
    days_elapsed: int = Field(default=3, ge=0)


class ExplainRequest(BaseModel):
    profile: dict = Field(description="企业档案")
