"""FastAPI 应用装配。

前后端分离约定：
- 后端只暴露 /api/v1/**，不托管前端静态文件
- CORS 白名单由 CORS_ORIGINS 控制
- 启动前先加载 .env，使 agents 的 ModelConfig.from_env() 能读到 LLM 配置
"""

from __future__ import annotations

import inspect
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


# serverless 环境（Vercel）不会稳定触发 lifespan，模块导入时也建一次表。
# init_db 内部有幂等标记，重复调用开销可忽略。
try:
    init_db()
except Exception:  # noqa: BLE001
    # 数据库暂时不可用不应阻止应用启动，健康检查仍需可访问
    pass


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url=None,
)

# Chrome 的私有网络访问（PNA）限制：公网页面请求 127.0.0.1 时，
# 浏览器会发带 Access-Control-Request-Private-Network 的预检，服务端需显式允许。
# Starlette 1.x 已内置该参数；旧版本没有则忽略（此时只能用隧道方案）。
_cors_kwargs: dict = {
    "allow_origins": settings.cors_origin_list,
    "allow_credentials": True,
    "allow_methods": ["GET", "POST", "OPTIONS"],
    "allow_headers": ["*"],
}
if "allow_private_network" in inspect.signature(CORSMiddleware.__init__).parameters:
    _cors_kwargs["allow_private_network"] = settings.allow_private_network

app.add_middleware(CORSMiddleware, **_cors_kwargs)


app.include_router(api_router, prefix=settings.api_prefix)

# 兼容：Vercel 的 rewrite 可能把 /api 前缀剥掉，双挂载保证两条路径都能路由
if settings.api_prefix != "/v1":
    app.include_router(api_router, prefix="/v1", include_in_schema=False)


@app.get("/healthz", include_in_schema=False)
def healthz() -> dict[str, str]:
    return {"status": "ok"}


# 线上（Vercel 单函数）由同一个 FastAPI 托管前端构建产物。
# 本地开发时 frontend/dist 可能不存在，此时不挂载，前端走 Vite dev server。
_static_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _static_dir.is_dir():
    # 挂载时必须放在最后：StaticFiles 会吞掉所有未匹配路径
    from fastapi.staticfiles import StaticFiles  # noqa: PLC0415

    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="spa")
else:

    @app.get("/", include_in_schema=False)
    def root_dev() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "api": settings.api_prefix,
        }
