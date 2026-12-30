"""政策问答的会话、消息与笔记。

为什么落库：会话和笔记原本只存在浏览器 localStorage，换设备就看不到了。
落库后同一个账号在手机和电脑上看到同一份历史。

三张表都带 user_id（消息通过 session 归属），查询一律带过滤；
删除会话时显式级联删消息与笔记——SQLite 默认不启用外键约束，不能指望 ON DELETE。
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(UTC)


class QaFile(Base):
    __tablename__ = "qa_files"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(160))
    size: Mapped[int] = mapped_column(Integer)
    received: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QaPart(Base):
    __tablename__ = "qa_file_parts"
    file_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    offset: Mapped[int] = mapped_column(Integer, primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)


class QaSignal(Base):
    """No raw questions, account IDs, amounts or document fields."""

    __tablename__ = "qa_skill_signals"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    version: Mapped[str] = mapped_column(String(24))
    route: Mapped[str] = mapped_column(String(16))
    state: Mapped[str] = mapped_column(String(24))
    gaps: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QaSession(Base):
    __tablename__ = "qa_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(60), default="新的对话")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, index=True
    )


class QaMessage(Base):
    __tablename__ = "qa_messages"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    session_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(12), nullable=False)  # user / assistant
    text: Mapped[str] = mapped_column(Text, default="")
    # 结构化答案（结论/依据/条件/置信度）原样存 JSON，前端刷新后还原成完整回答卡
    answer_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QaNote(Base):
    __tablename__ = "qa_notes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(String(32), nullable=False)
    message_id: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, default="")
    doc_no: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, index=True
    )


Index("ix_qa_messages_session_created", QaMessage.session_id, QaMessage.created_at)
