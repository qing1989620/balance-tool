"""注册、登录、登出、当前用户。

安全要点：
- 用户名统一小写存储，避免大小写绕过唯一约束
- 密码最短 8 位，需含字母与数字
- 登录失败不区分"用户不存在"与"密码错误"，避免枚举
- 所有关键动作写 audit_logs
"""

from __future__ import annotations

import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser, find_user_by_username, get_user_session
from app.core.db import get_db
from app.core.security import (
    SESSION_DAYS,
    hash_password,
    new_token,
    session_expiry,
    utcnow,
    verify_password,
)
from app.models.user import AuditLog, User, UserSession

router = APIRouter(prefix="/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{2,31}$")


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)
    display_name: str = Field(default="", max_length=40)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)


def _validate_password(pw: str) -> None:
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise HTTPException(status_code=400, detail="密码需同时包含字母和数字")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.client.host if request.client else "")[:45]


def _log(db: Session, user_id: str | None, action: str, detail: str, ip: str) -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:200], ip=ip))


@router.post("/register")
def register(payload: RegisterIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    username = payload.username.strip().lower()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="用户名需以字母开头，3–32 位，仅含字母、数字、下划线")
    _validate_password(payload.password)

    if find_user_by_username(db, username):
        raise HTTPException(status_code=409, detail="用户名已被占用")

    user = User(
        username=username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip() or username,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()

    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "register", f"username={username}", _client_ip(request))
    db.commit()

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name},
    }


@router.post("/login")
def login(payload: LoginIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    username = payload.username.strip().lower()
    user = find_user_by_username(db, username)

    if user is None or not verify_password(payload.password, user.password_hash):
        _log(db, user.id if user else None, "login_failed", f"username={username}", _client_ip(request))
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")

    user.last_login_at = utcnow()
    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "login", f"username={username}", _client_ip(request))
    db.commit()

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name},
    }


@router.post("/logout")
def logout(
    session: Annotated[UserSession, Depends(get_user_session)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    session.revoked = True
    _log(db, session.user_id, "logout", "", "")
    db.commit()
    return {"status": "ok"}


@router.get("/me")
def me(user: CurrentUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }
