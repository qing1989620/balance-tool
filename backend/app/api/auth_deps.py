"""认证依赖：从 Bearer token 解析当前用户。

隔离原则：所有需要用户身份的接口都依赖 `CurrentUser`，
业务查询一律带 `user_id` 过滤，不依赖"记得加 where"。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import utcnow
from app.models.user import User, UserSession
from app.core.config import settings
from app.models.studio import Access

RIGHTS = ("users", "usage", "upload", "billing", "personal", "publish")
LEVELS = ("read", "platform", "host")


def authority(user: User, db: Session):
    if user.is_admin and user.username == settings.admin_username.strip().lower():
        return {"owner": True, "level": "host", "rights": list(RIGHTS)}
    access = db.get(Access, user.id)
    if not access or access.level not in LEVELS:
        raise HTTPException(403, "该管理员尚未获分配权限")
    return {"owner": False, "level": access.level, "rights": access.rights}



def get_current_user(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")

    token = authorization.split(" ", 1)[1].strip()
    session = db.get(UserSession, token)
    if session is None or session.revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效")

    expires = session.expires_at
    now = utcnow()
    # SQLite 存的是无时区 datetime，比较前统一
    if expires.tzinfo is None:
        from datetime import timezone  # noqa: PLC0415

        expires = expires.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已过期")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不可用")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_admin(user: CurrentUser, request: Request, db: Annotated[Session, Depends(get_db)],
                      authorization: Annotated[str | None, Header()] = None) -> User:
    """管理接口专用：普通用户 token 一律 403。"""
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    if not (authorization or "")[7:].strip().startswith("ops."):
        raise HTTPException(403, "请从管理后台登录")
    permissions = authority(user, db)
    endpoint = request.scope["route"].path.split("/admin/")[-1].split("/")[0]
    if endpoint not in ("ops", "studio"):
        required = "users" if endpoint in ("overview", "users", "forum") else "usage" if endpoint == "usage" else None
        if not required or required not in permissions["rights"]:
            raise HTTPException(403, "当前账号无此管理权限")
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]


def get_user_session(
    db: Annotated[Session, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> UserSession:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="未登录")
    token = authorization.split(" ", 1)[1].strip()
    session = db.get(UserSession, token)
    if session is None or session.revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="登录已失效")
    return session


def find_user_by_username(db: Session, username: str) -> User | None:
    return db.execute(select(User).where(User.username == username)).scalar_one_or_none()


def find_user_by_email(db: Session, email: str) -> User | None:
    return db.execute(select(User).where(User.email == email)).scalar_one_or_none()
