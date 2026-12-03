"""系统级接口：健康检查、元信息、工具清单。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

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
            "note": "成本优先配置" if settings.llm_model.endswith("flash") else "",
        },
        "rule_set_version": settings.rule_set_version,
    }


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
