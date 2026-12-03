"""FastAPI 应用装配。

前后端分离约定：
- 后端只暴露 /api/v1/**，不托管前端静态文件
- CORS 白名单由 CORS_ORIGINS 控制
- 启动前先加载 .env，使 agents 的 ModelConfig.from_env() 能读到 LLM 配置
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# .env 位于 backend/ 根目录
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from app.api.v1.router import api_router  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.db import init_db  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时建表（幂等）；生产环境应改为 Alembic 迁移
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "api": settings.api_prefix,
    }
