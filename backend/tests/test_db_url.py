"""数据库连接串解析的回归测试。

线上踩过一次：DATABASE_URL 写成 sqlite:////opt/tax-data/app.db 时，
旧逻辑把它当成"非 SQLite"分支处理，于是
1. 不设 WAL / 外键 PRAGMA（并发写退化成默认日志模式）
2. 被追加 ?sslmode=require，pysqlite 不认，日志里刷 SAWarning

这两条都不会让服务挂掉，所以很容易被忽略——因此固定成用例。
"""

from __future__ import annotations

import pytest

from app.core import db


def test_sqlite_url_keeps_sqlite_branch(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:////opt/tax-data/app.db")
    url, is_sqlite = db._resolve_url()
    assert is_sqlite is True
    assert "sslmode" not in url


def test_empty_url_falls_back_to_local_sqlite(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")
    url, is_sqlite = db._resolve_url()
    assert is_sqlite is True
    assert url.startswith("sqlite:///")


def test_postgres_url_is_normalized(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@host:5432/db")
    url, is_sqlite = db._resolve_url()
    assert is_sqlite is False
    assert url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in url
