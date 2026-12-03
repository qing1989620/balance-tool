"""测算类结构化输出。

刻意把"解释"与"数值"分开：数值字段标明来源为引擎，模型只能复制不能生成。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from engine.models import PathOption


class KeyNumber(BaseModel):
    """关键数字。

    金额、分数用 value；等级、路径名等非数值信息放 text，
    避免把 "C" 这类枚举硬塞进 float 变成 0。
    """

    label: str
    value: float | None = Field(default=None, description="数值型结果；非数值时留空")
    text: str = Field(default="", description="非数值结果，如等级 C、路径 P1")
    unit: str = "元"
    source: str = Field(description="来源：engine 或 用户输入")


class CalcOutput(BaseModel):
    """测算输出。"""

    summary: str = Field(description="一句话结论，含推荐路径与净现金流")
    recommended_path: str | None = Field(default="", description="路径 ID，如 P1")
    key_numbers: list[KeyNumber] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    policy_citations: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "high"
    needs_human_review: bool = True
    paths: list[PathOption] = Field(default_factory=list, description="引擎返回的全部路径，原样透传")

    model_config = {"extra": "forbid"}
