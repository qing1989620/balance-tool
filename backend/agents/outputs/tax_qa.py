"""问答类结构化输出。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    doc_no: str = Field(description="政策文号，如 国家税务总局公告2025年第12号")
    clause: str = Field(description="条款，如 第十八条")
    quote: str = Field(default="", description="原文摘录，不超过120字")


class TaxAnswer(BaseModel):
    """问答输出。字段与 instructions 中的输出要求一一对应。"""

    conclusion: str = Field(description="一句话结论")
    basis: list[Citation] = Field(default_factory=list, description="政策依据")
    caveats: list[str] = Field(default_factory=list, description="适用条件与不确定性")
    confidence: Literal["high", "medium", "low"] = "medium"
    needs_human_review: bool = Field(default=True, description="是否需要持牌人员复核")

    calculation: Literal["credit", "repair", "refund", "paths"] | None = Field(
        default=None, description="仅在用户确实要做企业测算时选择本地任务。政策咨询留空。")

    model_config = {"extra": "forbid"}
