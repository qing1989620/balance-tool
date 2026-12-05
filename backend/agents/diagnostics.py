"""模型连通性诊断。

`settings.llm_ready` 只说明「有没有填 key」，不代表 key 能用。
这个模块做一次真实探测（调用 /models），并缓存 60 秒，
避免把「配置了」当成「已连通」——这一区别在运维排障时很关键。
"""

from __future__ import annotations

import threading
import time
from typing import Any

import httpx

from app.core.config import settings

_CACHE: dict[str, Any] = {"at": 0.0, "data": None}
_LOCK = threading.Lock()
_TTL = 60.0


def _probe_once() -> dict[str, Any]:
    started = time.perf_counter()
    base = (settings.llm_base_url or "").rstrip("/")

    if not settings.llm_ready:
        return {
            "ok": False,
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "latency_ms": 0,
            "error": "未配置 API Key",
            "checked_at": time.time(),
        }

    if not base:
        return {
            "ok": False,
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "latency_ms": 0,
            "error": "未配置 base_url",
            "checked_at": time.time(),
        }

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                f"{base}/models",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            )
        latency = int((time.perf_counter() - started) * 1000)

        if resp.status_code == 200:
            data = resp.json()
            ids = [m.get("id") for m in data.get("data", []) if isinstance(m, dict)]
            return {
                "ok": True,
                "provider": settings.llm_provider,
                "model": settings.llm_model,
                "model_available": settings.llm_model in ids,
                "available_models": ids[:8],
                "latency_ms": latency,
                "error": "",
                "checked_at": time.time(),
            }

        detail = ""
        try:
            detail = str(resp.json().get("error", ""))[:200]
        except Exception:  # noqa: BLE001
            detail = resp.text[:200]
        return {
            "ok": False,
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "latency_ms": latency,
            "error": f"HTTP {resp.status_code} {detail}".strip(),
            "checked_at": time.time(),
        }
    except Exception as exc:  # noqa: BLE001
        latency = int((time.perf_counter() - started) * 1000)
        return {
            "ok": False,
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "latency_ms": latency,
            "error": f"{type(exc).__name__}: {exc}"[:200],
            "checked_at": time.time(),
        }


def llm_health(force: bool = False) -> dict[str, Any]:
    """返回缓存的探测结果；force=True 时立即重测。"""
    now = time.time()
    with _LOCK:
        cached = _CACHE["data"]
        if not force and cached is not None and now - _CACHE["at"] < _TTL:
            return {**cached, "cached": True}

        result = _probe_once()
        _CACHE["data"] = result
        _CACHE["at"] = time.time()
        return {**result, "cached": False}


def llm_reachable() -> bool | None:
    """给 /meta 用的轻量状态：None 表示尚未探测过。"""
    with _LOCK:
        data = _CACHE["data"]
        return None if data is None else bool(data.get("ok"))
