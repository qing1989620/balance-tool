"""系统级接口：健康检查、元信息、工具清单。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

from agents.diagnostics import llm_health, llm_reachable
from agents.tools import build_registry
from app.core.config import settings

router = APIRouter(tags=["system"])

_RULES_DIR = Path(__file__).resolve().parents[3] / "rules"


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "tax-credit-agent", "version": settings.app_version}


@router.get("/meta")
def meta() -> dict[str, Any]:
    """前端启动时拉一次，用于显示模型状态与规则库版本。"""
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "api_prefix": settings.api_prefix,
        "llm": {
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "ready": settings.llm_ready,
            "reachable": llm_reachable(),
            "timeout": settings.llm_timeout,
            "note": "成本优先配置" if settings.llm_model.endswith("flash") else "",
        },
        "rule_set_version": settings.rule_set_version,
    }


@router.get("/llm/health")
def model_health(force: bool = False) -> dict[str, Any]:
    """真实探测模型服务是否可达。

    区别于 /meta 里的 ready（只表示配了 key）：这里会真的发一次请求。
    force=true 可跳过 60 秒缓存，部署后自检用。
    """
    return llm_health(force=force)


@router.get("/rules/summary")
def rules_summary() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name in ("credit_rules", "refund_rules"):
        path = _RULES_DIR / f"{name}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        out[name] = data.get("meta", {})
    return out


@router.get("/tools")
def list_tools() -> list[dict[str, str]]:
    return build_registry().describe()
