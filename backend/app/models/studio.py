"""Private administrator workspaces, distinct from customer Q&A."""
import time
import uuid

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def uid():
    return uuid.uuid4().hex


class Access(Base):
    __tablename__ = "admin_access"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    level: Mapped[str] = mapped_column(String(16))
    rights: Mapped[list] = mapped_column(JSON)


class Thread(Base):
    __tablename__ = "admin_threads"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(100), default="新对话")
    budget: Mapped[int] = mapped_column(default=32000)
    touched: Mapped[float] = mapped_column(default=time.time)


class PersonalSpace(Base):
    """Existing threads remain work threads. A non-null library owner denotes the private folder."""
    __tablename__ = "admin_personal_spaces"
    thread: Mapped[str] = mapped_column(ForeignKey("admin_threads.id", ondelete="CASCADE"), primary_key=True)
    library_owner: Mapped[str | None] = mapped_column(ForeignKey("users.id"), unique=True)


class Turn(Base):
    __tablename__ = "admin_turns"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    thread: Mapped[str] = mapped_column(ForeignKey("admin_threads.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[dict] = mapped_column(JSON)
    attachments: Mapped[list] = mapped_column(JSON)
    included: Mapped[bool] = mapped_column(default=True)
    at: Mapped[float] = mapped_column(default=time.time)


class Upload(Base):
    __tablename__ = "admin_uploads"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    thread: Mapped[str] = mapped_column(ForeignKey("admin_threads.id", ondelete="CASCADE"), index=True)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    size: Mapped[int]
    readable: Mapped[bool]


class Meter(Base):
    __tablename__ = "admin_meter"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(String(32), index=True)
    thread: Mapped[str] = mapped_column(String(32), index=True)
    at: Mapped[float] = mapped_column(default=time.time)
    model: Mapped[str] = mapped_column(String(64))
    incoming: Mapped[int]
    cached: Mapped[int]
    outgoing: Mapped[int]
    low: Mapped[float]
    high: Mapped[float]



class Transfer(Base):
    """The file is invisible to chat and download until its Upload row commits."""
    __tablename__ = "admin_transfers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    thread: Mapped[str] = mapped_column(ForeignKey("admin_threads.id", ondelete="CASCADE"), index=True)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    size: Mapped[int]
    hashes: Mapped[list] = mapped_column(JSON)
    received: Mapped[int] = mapped_column(default=0)
    touched: Mapped[float] = mapped_column(default=time.time)
    digest: Mapped[str] = mapped_column(String(64), default="")


class ProjectNode(Base):
    """Paths are logical names only. Object IDs never come from a client."""
    __tablename__ = "studio_nodes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    personal: Mapped[bool]
    path: Mapped[str] = mapped_column(String(512))
    directory: Mapped[bool]
    revision: Mapped[str] = mapped_column(String(32), default=uid)
    size: Mapped[int] = mapped_column(default=0)
    touched: Mapped[float] = mapped_column(default=time.time)
    __table_args__ = (UniqueConstraint("owner", "personal", "path"),)


class StudioSite(Base):
    __tablename__ = "studio_sites"
    slug: Mapped[str] = mapped_column(String(48), primary_key=True)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    personal: Mapped[bool]
    folder: Mapped[str] = mapped_column(String(512))
    files: Mapped[dict] = mapped_column(JSON)
    size: Mapped[int]
    touched: Mapped[float] = mapped_column(default=time.time)


class ThreadFolder(Base):
    """A folder keeps its identity when renamed. Unlinked chats stay at the root."""
    __tablename__ = "studio_thread_folders"
    thread: Mapped[str] = mapped_column(ForeignKey("admin_threads.id", ondelete="CASCADE"), primary_key=True)
    folder: Mapped[str] = mapped_column(ForeignKey("studio_nodes.id", ondelete="CASCADE"), index=True)


class ProjectTransfer(Base):
    """Reserved project space. Only verified objects appear in the tree."""
    __tablename__ = "studio_project_transfers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    personal: Mapped[bool]
    path: Mapped[str] = mapped_column(String(512))
    size: Mapped[int]
    hashes: Mapped[list] = mapped_column(JSON)
    received: Mapped[int] = mapped_column(default=0)
    touched: Mapped[float] = mapped_column(default=time.time)
    digest: Mapped[str] = mapped_column(String(64), default="")
