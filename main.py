"""Vercel 入口。

Vercel 的 FastAPI 框架预设会在仓库根查找 `main.py` / `app.py` / `index.py`，
并把**所有请求**路由到这里的 `app`。前端静态文件由同一个 FastAPI 实例托管，
因此只需要一个函数、一份部署。

本地开发不使用这个文件（直接跑 backend/app/main.py，前端走 Vite）。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.main import app  # noqa: E402

__all__ = ["app"]
