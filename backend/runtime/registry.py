"""工具注册表与风险分级。

对应"工具层"的工程要求：MCP 让 Agent 能发现工具，但工具是否安全可靠
必须由平台侧的注册表与权限引擎保证，而不是靠模型自觉。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class RiskLevel(str, Enum):
    READ = "read"              # 只读计算，可直接执行
    WRITE = "write"            # 产生本地副作用，需租户具备写权限
    DANGEROUS = "dangerous"    # 外部副作用，必须人工审批


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    risk: RiskLevel
    handler: Callable[..., Any]
    input_schema: str = ""
    requires_approval: bool = False


@dataclass
class ToolRegistry:
    """工具注册与查找。"""

    _tools: dict[str, ToolSpec] = field(default_factory=dict)

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self._tools:
            raise ValueError(f"tool already registered: {spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        if name not in self._tools:
            raise KeyError(f"unknown tool: {name}")
        return self._tools[name]

    def list_read_tools(self) -> list[ToolSpec]:
        return [t for t in self._tools.values() if t.risk == RiskLevel.READ]

    def describe(self) -> list[dict[str, str]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "risk": t.risk.value,
                "requires_approval": str(t.requires_approval),
            }
            for t in self._tools.values()
        ]
