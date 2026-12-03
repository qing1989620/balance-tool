"""API 依赖装配。

把 AgentDeps 的构建从路由里抽出来，路由只关心参数与响应。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header

from agents.deps import AgentDeps, TenantContext
from engine import cashflow, credit, refund


def get_tenant(x_tenant_id: Annotated[str | None, Header()] = None,
               x_tenant_role: Annotated[str | None, Header()] = None) -> TenantContext:
    """从请求头解析租户。未传时退化为单租户演示。"""
    return TenantContext(
        tenant_id=x_tenant_id or "demo",
        org_name="演示代账机构",
        role=(x_tenant_role or "reviewer"),
    )


def get_deps(tenant: Annotated[TenantContext, Depends(get_tenant)]) -> AgentDeps:
    return AgentDeps(
        tenant=tenant,
        credit=credit,
        refund=refund,
        decision=cashflow,
    )


Deps = Annotated[AgentDeps, Depends(get_deps)]
