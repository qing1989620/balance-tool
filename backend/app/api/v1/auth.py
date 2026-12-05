"""注册、登录、登出、当前用户。

安全要点：
- 用户名统一小写存储，避免大小写绕过唯一约束
- 密码最短 8 位，需含字母与数字
- 登录失败不区分"用户不存在"与"密码错误"，避免枚举
- 所有关键动作写 audit_logs
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser, find_user_by_username, get_user_session
from app.core import sms
from app.core.config import settings
from app.core.db import get_db
from app.core.security import (
    SESSION_DAYS,
    hash_code,
    hash_password,
    new_token,
    session_expiry,
    utcnow,
    verify_code,
    verify_password,
)
from app.models.user import AuditLog, PhoneCode, User, UserSession

router = APIRouter(prefix="/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{2,31}$")
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
MAX_CODE_ATTEMPTS = 5


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)
    display_name: str = Field(default="", max_length=40)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)


class SmsSendIn(BaseModel):
    phone: str = Field(min_length=11, max_length=14)


class SmsLoginIn(BaseModel):
    phone: str = Field(min_length=11, max_length=14)
    code: str = Field(min_length=4, max_length=8)


def _normalize_phone(raw: str) -> str:
    """只接受中国大陆 11 位手机号。带 +86 / 空格 / 横线的一并清掉。"""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("86") and len(digits) == 13:
        digits = digits[2:]
    if not PHONE_RE.match(digits):
        raise HTTPException(status_code=400, detail="请填写正确的 11 位手机号")
    return digits


def _mask(phone: str) -> str:
    return phone[:3] + "****" + phone[-4:]


def _as_utc(value: datetime) -> datetime:
    """SQLite 读回来的时间常常是 naive，比较前统一成 UTC，避免 TypeError。"""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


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


@router.post("/sms/send")
def sms_send(payload: SmsSendIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """发送登录验证码。

    三步限流：同一号码 60 秒内只能发一次、同一号码每天最多 10 条、
    验证码 5 分钟过期且一次性消费。任何一步都不依赖前端自觉。
    """
    phone = _normalize_phone(payload.phone)

    if not settings.sms_enabled:
        raise HTTPException(
            status_code=503,
            detail="短信服务尚未开通，请先用用户名和密码登录。",
        )

    last = db.execute(
        select(PhoneCode).where(PhoneCode.phone == phone).order_by(PhoneCode.created_at.desc()).limit(1)
    ).scalar_one_or_none()
    left = sms.cooldown_left(last.created_at if last else None)
    if left > 0:
        raise HTTPException(status_code=429, detail=f"发送太频繁，请 {left} 秒后再试")

    # 当日条数在 Python 里比：SQLite 存的是带时区的字符串，SQL 侧比较容易因格式不一致误判
    stamps = db.execute(select(PhoneCode.created_at).where(PhoneCode.phone == phone)).scalars().all()
    today = sms.now().date()
    sent_today = sum(1 for s in stamps if s and _as_utc(s).date() == today)
    if sent_today >= settings.sms_daily_limit_per_phone:
        raise HTTPException(status_code=429, detail="该号码今日验证码发送次数已达上限，请明天再试")

    code = sms.generate_code()
    try:
        result = sms.send(phone, code)
    except sms.SmsError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    db.add(
        PhoneCode(
            phone=phone,
            code_hash=hash_code(code),
            expires_at=sms.ttl_deadline(),
            ip=_client_ip(request),
        )
    )
    _log(db, None, "sms_send", f"phone={_mask(phone)}", _client_ip(request))
    db.commit()

    body: dict[str, Any] = {
        "sent": True,
        "phone": _mask(phone),
        "ttl_seconds": settings.sms_code_ttl_seconds,
        "resend_after": settings.sms_resend_interval_seconds,
    }
    # 只有 mock 驱动 + 显式 dev_mode 才回验证码，方便没有短信通道时把流程走通
    if result.get("dev_code"):
        body["dev_code"] = result["dev_code"]
        body["dev_note"] = "当前为本地演示模式，验证码由服务端直接返回"
    return body


@router.post("/sms/login")
def sms_login(payload: SmsLoginIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """手机号 + 验证码登录。号码未注册时自动建号（不设密码，后续可补）。"""
    phone = _normalize_phone(payload.phone)
    code = (payload.code or "").strip()

    if not settings.sms_enabled:
        raise HTTPException(status_code=503, detail="短信服务尚未开通，请先用用户名和密码登录。")

    record = db.execute(
        select(PhoneCode)
        .where(PhoneCode.phone == phone, PhoneCode.used_at.is_(None))
        .order_by(PhoneCode.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if record is None:
        raise HTTPException(status_code=400, detail="验证码无效，请重新获取")
    if record.attempts >= MAX_CODE_ATTEMPTS:
        raise HTTPException(status_code=429, detail="该验证码尝试次数过多，请重新获取")
    if record.expires_at and _as_utc(record.expires_at) < sms.now():
        raise HTTPException(status_code=400, detail="验证码已过期，请重新获取")

    if not verify_code(code, record.code_hash):
        record.attempts += 1
        _log(db, None, "sms_login_failed", f"phone={_mask(phone)} attempts={record.attempts}", _client_ip(request))
        db.commit()
        raise HTTPException(status_code=401, detail="验证码不正确")

    record.used_at = utcnow()

    user = db.execute(select(User).where(User.phone == phone)).scalar_one_or_none()
    created = False
    if user is None:
        user = User(
            username=f"u{phone}",
            password_hash=hash_password(new_token()[:24]),  # 占位：此账号只走验证码登录
            display_name=f"用户{phone[-4:]}",
            phone=phone,
            last_login_at=utcnow(),
        )
        db.add(user)
        db.flush()
        created = True
    elif not user.is_active:
        db.commit()
        raise HTTPException(status_code=403, detail="账号已停用")

    user.last_login_at = utcnow()
    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "sms_login", f"phone={_mask(phone)} created={int(created)}", _client_ip(request))
    db.commit()

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name},
        "created": created,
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
