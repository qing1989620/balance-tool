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

from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "app.db"


def _sqlite_path() -> Path:
    """选一个可写位置。

    Vercel/Lambda 的文件系统除 /tmp 外都是只读的。早期版本直接在仓库里 mkdir，
    在 serverless 上会抛 Read-only file system，而这是模块导入期异常，
    表现为整个函数 500（FUNCTION_INVOCATION_FAILED）。

    因此：本地用 backend/data（持久）；serverless 用 /tmp（临时，能跑但不持久）。
    """
    is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    candidates = [Path("/tmp") / "app.db"] if is_serverless else [DB_PATH]
    candidates.append(Path("/tmp") / "app.db")

    for candidate in candidates:
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            probe = candidate.parent / ".write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    raise RuntimeError("找不到可写目录用于 SQLite")


def _resolve_url() -> tuple[str, bool]:
    """返回 (连接串, 是否 SQLite)。"""
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        return f"sqlite:///{_sqlite_path()}", True

    # 显式给了 sqlite:// 的连接串也必须走 SQLite 分支。
    # 否则会漏掉 WAL 与外键 PRAGMA，还会被下面塞一个 pysqlite 不认识的 sslmode
    # （线上实测报 SAWarning，日志噪声之外更麻烦的是并发写没走 WAL）。
    if raw.startswith("sqlite"):
        return raw, True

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
    from app.models import desk, qa, studio, user  # noqa: F401, PLC0415

    Base.metadata.create_all(bind=engine)
    _migrate_lightweight()
    _seed_admin()
    _initialized = True


def _migrate_lightweight() -> None:
    """给已存在的表补新增列。

    create_all 不会修改已有表结构，因此新增字段必须显式 ALTER。
    只处理列清单里登记过的项，避免"自动迁移"带来的不可控行为。
    """
    if engine.dialect.name != "sqlite":
        return
    from sqlalchemy import text  # noqa: PLC0415

    pending = [
        ("user_profiles", "has_housing_rent", "BOOLEAN DEFAULT 0 NOT NULL"),
        # 手机号验证码登录上线时新增；老库不会自动加列，漏了这里线上必 500
        ("users", "phone", "VARCHAR(20)"),
        # 邮箱验证上线时新增；email_verified_at 为空表示"填了但没验证"
        ("users", "email", "VARCHAR(254)"),
        ("users", "email_verified_at", "DATETIME"),
        ("users", "is_admin", "BOOLEAN DEFAULT 0 NOT NULL"),
    ]
    with engine.begin() as conn:
        for table, column, ddl in pending:
            cols = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})"))}
            if cols and column not in cols:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        # 唯一索引：SQLite 允许多个 NULL，因此"可空且唯一"成立
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_phone_unique ON users(phone) "
                "WHERE phone IS NOT NULL"
            )
        )
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email_unique ON users(email) "
                "WHERE email IS NOT NULL"
            )
        )


def _seed_admin() -> None:
    """首次启动时按 ADMIN_* 环境变量建管理员。

    只在用户名不存在时创建；已存在则原样保留，避免每次部署把线上
    管理员密码重置回 .env 里的初始值。用户名被普通账号占用时跳过，
    不静默提权——那等于把普通用户变成管理员。
    """
    from app.core.config import settings  # noqa: PLC0415

    username = settings.admin_username.strip().lower()
    password = settings.admin_password.strip()
    if not username or not password:
        return

    from app.core.security import hash_password  # noqa: PLC0415
    from app.models.user import User  # noqa: PLC0415

    with SessionLocal() as db:
        existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if existing is not None:
            return
        db.add(
            User(
                username=username,
                password_hash=hash_password(password),
                display_name="系统管理员",
                is_admin=True,
            )
        )
        db.commit()
