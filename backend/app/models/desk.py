"""日报索引、期次与社区。用户内容与官方资料分表，不能进入政策检索。"""
from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def uid():
    return uuid4().hex


def now():
    return datetime.now(timezone.utc)


class Source(Base):
    __tablename__ = "desk_sources"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    url: Mapped[str] = mapped_column(String(500), unique=True)
    title: Mapped[str] = mapped_column(String(250), index=True)
    publisher: Mapped[str] = mapped_column(String(60))
    category: Mapped[str] = mapped_column(String(16))
    published: Mapped[date] = mapped_column(Date, index=True)
    collected: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    excerpt: Mapped[str] = mapped_column(Text)


class Issue(Base):
    __tablename__ = "desk_issues"
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    articles: Mapped[str] = mapped_column(Text)
    study: Mapped[str] = mapped_column(Text)
    channels: Mapped[int]
    new_count: Mapped[int]


class Post(Base):
    __tablename__ = "desk_posts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    author: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    parent: Mapped[str | None] = mapped_column(ForeignKey("desk_posts.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(90), default="")
    kind: Mapped[str] = mapped_column(String(12))
    body: Mapped[str] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(ForeignKey("desk_sources.id"))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    status: Mapped[str] = mapped_column(String(16), default="visible", index=True)
    resolved: Mapped[bool] = mapped_column(default=False)


class Reaction(Base):
    __tablename__ = "desk_reactions"
    __table_args__ = (UniqueConstraint("post", "actor", "kind"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    post: Mapped[str] = mapped_column(ForeignKey("desk_posts.id", ondelete="CASCADE"), index=True)
    actor: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(String(100), default="")
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    reviewed: Mapped[bool] = mapped_column(default=False)


class Member(Base):
    """Only published profiles appear in member search. The login id stays internal."""
    __tablename__ = "desk_members"
    owner: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    handle: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(40))
    bio: Mapped[str] = mapped_column(String(180), default="")
    avatar: Mapped[str] = mapped_column(String(32), default="")


class Portrait(Base):
    __tablename__ = "desk_portraits"
    owner: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[str] = mapped_column(Text)


class Signature(Base):
    """Old posts made under the pseudonym policy must never link to the author's account."""
    __tablename__ = "desk_signatures"
    post: Mapped[str] = mapped_column(ForeignKey("desk_posts.id", ondelete="CASCADE"), primary_key=True)


class Follow(Base):
    __tablename__ = "desk_follows"
    follower: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    target: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
