"""Agent 运行依赖（依赖注入）。

设计要点：
- TenantContext 隔离租户，所有工具调用必须携带，便于审计与配额。
- 引擎句柄以"接口"而非"实现"注入，便于用假引擎做单测。
- 不在此处读取环境变量密钥，交由上层装配。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from engine.models import DecisionResult, EnterpriseProfile, CreditResult, RefundResult


@dataclass(frozen=True)
class TenantContext:
    """租户上下文。代账机构视角：一个 tenant 对应一家代账机构。"""

    tenant_id: str
    org_name: str
    role: str = "bookkeeper"  # bookkeeper | reviewer | admin
    trace_id: str = ""

    def can_write(self) -> bool:
        return self.role in ("reviewer", "admin")


class CreditEngine(Protocol):
    def evaluate(self, profile: EnterpriseProfile) -> CreditResult: ...


class RefundEngine(Protocol):
    def evaluate(self, profile: EnterpriseProfile, grade) -> RefundResult: ...


class DecisionEngine(Protocol):
    def simulate(self, profile: EnterpriseProfile) -> DecisionResult: ...


@dataclass
class AgentDeps:
    """一次 Agent 运行所需的全部外部依赖。"""

    tenant: TenantContext
    credit: CreditEngine
    refund: RefundEngine
    decision: DecisionEngine
    started_at: datetime = field(default_factory=datetime.now)
