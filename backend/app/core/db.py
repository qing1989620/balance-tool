"""数据库连接。

两套后端：
- 本地开发：SQLite（零配置、单文件、WAL）
- 线上部署（Vercel 等 serverless）：Postgres，读 `DATABASE_URL`

为什么必须换：serverless 的文件系统是临时的，SQLite 写进去重启就丢，
用户注册完下次访问就没了。这不是优化问题，是能不能用的问题。

切换方式：设置 `DATABASE_URL` 即走 Postgres，不设置则回落 SQLite。
"""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "app.db"


def _resolve_url() -> tuple[str, bool]:
    """返回 (连接串, 是否 SQLite)。"""
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{DB_PATH}", True

    # Vercel/Neon 等常给 postgres://，SQLAlchemy 需要 postgresql+psycopg://
    if raw.startswith("postgres://"):
        raw = raw.replace("postgres://", "postgresql+psycopg://", 1)
    elif raw.startswith("postgresql://"):
        raw = raw.replace("postgresql://", "postgresql+psycopg://", 1)

    # serverless 环境下连接数有限，用小池 + 预检
    if "sslmode=" not in raw:
        sep = "&" if "?" in raw else "?"
        raw = f"{raw}{sep}sslmode=require"
    return raw, False


DATABASE_URL, IS_SQLITE = _resolve_url()

if IS_SQLITE:
    engine = create_engine(
        DATABASE_URL, connect_args={"check_same_thread": False}, pool_pre_ping=True
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=2, max_overflow=2)


if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ANN001, ARG001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


_initialized = False


def init_db() -> None:
    """建表。幂等，serverless 冷启动可反复调用。

    生产环境应换 Alembic 迁移；当前阶段用 create_all 争取先跑起来。
    """
    global _initialized
    if _initialized:
        return
    from app.models import user  # noqa: F401, PLC0415

    Base.metadata.create_all(bind=engine)
    _initialized = True
