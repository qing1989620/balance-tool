"""Vercel 入口。

Vercel 的 FastAPI 框架预设会在仓库根查找入口文件，并把所有请求路由到 `app`。
前端静态文件由同一个 FastAPI 实例托管，因此只需要一个函数、一份部署。

这里对导入做了兜底：若 backend 因依赖或环境问题导入失败，
返回一个带诊断信息的 JSON，而不是让整个函数抛 500 无从排查。
"""

from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

_IMPORT_ERROR = ""

try:
    from app.main import app  # noqa: E402
except Exception:  # noqa: BLE001
    _IMPORT_ERROR = traceback.format_exc(limit=6)
    print("[fatal] backend import failed:/n" + _IMPORT_ERROR, flush=True)

    from fastapi import FastAPI  # noqa: PLC0415
    from fastapi.responses import JSONResponse  # noqa: PLC0415

    app = FastAPI(title="税信推演（降级模式）")

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])
    def degraded(path: str) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": "backend_import_failed",
                "detail": _IMPORT_ERROR.splitlines()[-1] if _IMPORT_ERROR else "unknown",
                "traceback_tail": _IMPORT_ERROR.splitlines()[-8:],
                "hints": [
                    "检查 DATABASE_URL 是否可连接（格式 postgresql://user:pw@host/db）",
                    "检查 Vercel 构建日志中 pip install 是否成功",
                    "检查 Python 版本是否与 .python-version 一致",
                ],
                "env": {
                    "has_database_url": bool(os.getenv("DATABASE_URL")),
                    "has_llm_key": bool(os.getenv("DEEPSEEK_API_KEY")),
                    "vercel": os.getenv("VERCEL", ""),
                },
            },
        )

__all__ = ["app"]
