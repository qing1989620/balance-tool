"""权限引擎。

原则：Agent 可以自主决策，但自主决策不等于无限授权。
每次高风险操作都要独立判定，不依赖模型"会自觉"。
"""

from __future__ import annotations

from dataclasses import dataclass

from agents.deps import TenantContext
from runtime.registry import RiskLevel, ToolSpec


@dataclass(frozen=True)
class PermissionDecision:
    allowed: bool
    reason: str


def check(tool: ToolSpec, tenant: TenantContext, approved: bool = False) -> PermissionDecision:
    """对单次工具调用做权限判定。"""
    if tool.risk == RiskLevel.READ:
        return PermissionDecision(True, "只读计算，无需额外授权")

    if tool.risk == RiskLevel.WRITE:
        if tenant.can_write():
            return PermissionDecision(True, f"角色 {tenant.role} 具备写权限")
        return PermissionDecision(False, f"角色 {tenant.role} 不具备写权限")

    if tool.risk == RiskLevel.DANGEROUS:
        if not approved:
            return PermissionDecision(False, "高风险操作，需人工审批")
        if tenant.role != "admin":
            return PermissionDecision(False, "仅管理员可执行高风险操作")
        return PermissionDecision(True, "已获人工审批且角色为管理员")

    return PermissionDecision(False, "未知风险等级")
