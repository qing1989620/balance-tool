"""Vercel Serverless 入口。

Vercel 的 Python runtime 会把 `api/` 下的模块作为函数，要求模块级暴露 `app`
（ASGI）或 `handler`（WSGI）。这里把 backend 目录加入 path 后直接复用同一个
FastAPI 实例，保证本地与线上是同一套代码。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402

__all__ = ["app"]
