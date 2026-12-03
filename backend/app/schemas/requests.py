"""请求体模型。

领域模型（EnterpriseProfile 等）复用 engine.models，避免两套字段漂移。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class QARequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class RepairPreviewRequest(BaseModel):
    profile: dict = Field(description="企业档案，字段同 engine.models.EnterpriseProfile")
    item_ids: list[str] = Field(default=["D03"])
    days_elapsed: int = Field(default=3, ge=0)


class ExplainRequest(BaseModel):
    profile: dict = Field(description="企业档案")
