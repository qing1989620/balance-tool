"""Vercel Serverless 入口（api 目录，文件系统函数）。

Vercel 对 api/ 下的 Python 文件按路径映射为函数。这里复用 backend 的 FastAPI
实例，并把 /v1 与 /api/v1 两种前缀都挂上，兼容前缀被剥离的情况。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

try:
    from app.main import app  # noqa: E402
except Exception:  # noqa: BLE001
    import traceback

    detail = traceback.format_exc(limit=6)
    print("[fatal] backend import failed:/n" + detail, flush=True)

    from fastapi import FastAPI  # noqa: PLC0415
    from fastapi.responses import JSONResponse  # noqa: PLC0415

    app = FastAPI(title="degraded")

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"])
    def degraded(path: str) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"error": "backend_import_failed", "tail": detail.splitlines()[-8:]},
        )

__all__ = ["app"]
