"""注册、登录、登出、当前用户。

安全要点：
- 用户名统一小写存储，避免大小写绕过唯一约束
- 密码最短 8 位，需含字母与数字
- 登录失败不区分"用户不存在"与"密码错误"，避免枚举
- 所有关键动作写 audit_logs
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.auth_deps import (
    CurrentUser,
    find_user_by_email,
    find_user_by_username,
    get_user_session,
)
from app.core import mailer, sms
from app.core.captcha import consume_captcha, issue_captcha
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
from app.models.user import AuditLog, CaptchaCode, EmailCode, PhoneCode, User, UserSession

router = APIRouter(prefix="/auth", tags=["auth"])

USERNAME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{2,31}$")
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
MAX_CODE_ATTEMPTS = 5


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=64)
    display_name: str = Field(default="", max_length=40)
    # 默认必须邮箱验证（EMAIL_REQUIRE_FOR_REGISTER=true）；
    # 字段保留默认值，仅为兼容关闭该开关的旧客户端。
    email: str = Field(default="", max_length=254)
    code: str = Field(default="", max_length=8)
    # 注册防刷：图形验证码。生产环境必须带上；未带直接 400。
    captcha_id: str = Field(default="", max_length=64)
    captcha_code: str = Field(default="", max_length=8)


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)


class SmsSendIn(BaseModel):
    phone: str = Field(min_length=11, max_length=14)


class SmsLoginIn(BaseModel):
    phone: str = Field(min_length=11, max_length=14)
    code: str = Field(min_length=4, max_length=8)


class EmailSendIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    purpose: Literal["register", "login", "reset"] = "login"
    # 注册发码也走图形验证码，防止脚本绕过注册直接刷邮件。
    captcha_id: str = Field(default="", max_length=64)
    captcha_code: str = Field(default="", max_length=8)


class EmailLoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=4, max_length=8)


class EmailBindSendIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class EmailBindIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=4, max_length=8)


class EmailResetIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=4, max_length=8)
    new_password: str = Field(min_length=8, max_length=64)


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


def _normalize_email(raw: str) -> str:
    try:
        return mailer.normalize_email(raw)
    except mailer.EmailError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _mask_email(email: str) -> str:
    return mailer.mask_email(email)


def _latest_email_code(db: Session, email: str, purpose: str, user_id: str | None = None) -> EmailCode | None:
    stmt = select(EmailCode).where(
        EmailCode.email == email,
        EmailCode.purpose == purpose,
        EmailCode.used_at.is_(None),
    )
    if user_id is not None:
        stmt = stmt.where(EmailCode.user_id == user_id)
    return db.execute(stmt.order_by(EmailCode.created_at.desc()).limit(1)).scalar_one_or_none()


def _consume_email_code(
    db: Session,
    email: str,
    purpose: str,
    code: str,
    user_id: str | None = None,
) -> EmailCode:
    """校验并消费一条邮箱验证码；失败抛 400/429，成功标记 used_at。"""
    record = _latest_email_code(db, email, purpose, user_id)
    if record is None:
        raise HTTPException(status_code=400, detail="验证码无效，请重新获取")
    if record.attempts >= MAX_CODE_ATTEMPTS:
        raise HTTPException(status_code=429, detail="该验证码尝试次数过多，请重新获取")
    if record.expires_at and _as_utc(record.expires_at) < mailer.now():
        raise HTTPException(status_code=400, detail="验证码已过期，请重新获取")

    if not verify_code(code.strip(), record.code_hash):
        record.attempts += 1
        db.commit()
        raise HTTPException(status_code=401, detail="验证码不正确")

    record.used_at = utcnow()
    return record


def _issue_email_code(
    db: Session,
    email: str,
    purpose: str,
    ip: str,
    user_id: str | None = None,
) -> dict[str, Any]:
    """发码：限频 → 发信 → 落库。未配置 SMTP 时明确 503。"""
    if not settings.email_enabled:
        raise HTTPException(
            status_code=503,
            detail="邮箱服务尚未开通，请联系管理员配置 SMTP 后再试。",
        )

    last = _latest_email_code(db, email, purpose, user_id)
    left = mailer.cooldown_left(last.created_at if last else None)
    if left > 0:
        raise HTTPException(status_code=429, detail=f"发送太频繁，请 {left} 秒后再试")

    # 同一邮箱所有用途合并计数，避免换 purpose 绕过日上限
    stamps = db.execute(select(EmailCode.created_at).where(EmailCode.email == email)).scalars().all()
    today = mailer.now().date()
    sent_today = sum(1 for stamp in stamps if stamp and _as_utc(stamp).date() == today)
    if sent_today >= settings.email_daily_limit_per_address:
        raise HTTPException(status_code=429, detail="该邮箱今日验证码发送次数已达上限，请明天再试")

    code = mailer.generate_code()
    try:
        mailer.send(email, code, purpose)
    except mailer.EmailError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    db.add(
        EmailCode(
            email=email,
            code_hash=hash_code(code),
            purpose=purpose,
            user_id=user_id,
            expires_at=mailer.ttl_deadline(),
            ip=ip,
        )
    )
    _log(db, user_id, f"email_send_{purpose}", f"email={_mask_email(email)}", ip)
    db.commit()

    body: dict[str, Any] = {
        "sent": True,
        "email": _mask_email(email),
        "ttl_seconds": settings.email_code_ttl_seconds,
        "resend_after": settings.email_resend_interval_seconds,
    }
    # 与短信同样的双开关：只有 DEBUG + EMAIL_DEV_MODE 才可能回码
    if settings.email_dev_mode and settings.debug:
        body["dev_code"] = code
        body["dev_note"] = "当前为本地调试模式，验证码由服务端直接返回"
    return body


def _find_login_user(db: Session, identifier: str) -> User | None:
    """登录标识：带 @ 按邮箱找，否则按用户名找。

    邮箱格式不合法时返回 None，让外层统一报"账号或密码错误"，
    不通过 400/401 的差异暴露"这是不是邮箱"。
    """
    if "@" in identifier:
        try:
            email = mailer.normalize_email(identifier)
        except mailer.EmailError:
            return None
        return find_user_by_email(db, email)
    return find_user_by_username(db, identifier)


def _user_payload(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "email": user.email,
        "email_verified": bool(user.email_verified_at),
    }


def _as_utc(value: datetime) -> datetime:
    """SQLite 读回来的时间常常是 naive，比较前统一成 UTC，避免 TypeError。"""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _validate_password(pw: str) -> None:
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise HTTPException(status_code=400, detail="密码需同时包含字母和数字")


def _validate_register_email(email: str) -> None:
    """注册专用邮箱校验：拦掉 `+` 子地址这类"一个邮箱无限衍生"的写法。"""
    if "+" in email:
        raise HTTPException(status_code=400, detail="注册邮箱不支持使用 + 子地址，请使用主邮箱地址")


def _register_ip_today_count(db: Session, ip: str) -> int:
    """同一 IP 当日注册次数。审计日志按天统计，防止换邮箱继续刷号。"""
    today = utcnow().date()
    rows = db.execute(
        select(AuditLog.created_at).where(AuditLog.action == "register", AuditLog.ip == ip)
    ).scalars().all()
    return sum(1 for stamp in rows if stamp and _as_utc(stamp).date() == today)


def _email_send_ip_today_count(db: Session, ip: str) -> int:
    """同一 IP 当日发码次数。防止自动化脚本换邮箱刷邮件。"""
    today = mailer.now().date()
    rows = db.execute(
        select(EmailCode.created_at).where(EmailCode.ip == ip)
    ).scalars().all()
    return sum(1 for stamp in rows if stamp and _as_utc(stamp).date() == today)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.client.host if request.client else "")[:45]


def _log(db: Session, user_id: str | None, action: str, detail: str, ip: str) -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:200], ip=ip))


@router.get("/captcha")
def get_captcha(request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """给注册页提供图形验证码。前端只需要展示图片并把 id 一起带上。"""
    return issue_captcha(db, _client_ip(request), settings.captcha_ttl_seconds)


@router.post("/register")
def register(payload: RegisterIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    username = payload.username.strip().lower()
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="用户名需以字母开头，3–32 位，仅含字母、数字、下划线")
    _validate_password(payload.password)

    # 注册防刷：先做 IP 限频和图形验证码，再走业务逻辑。
    ip = _client_ip(request)
    if _register_ip_today_count(db, ip) >= settings.register_ip_daily_limit:
        raise HTTPException(status_code=429, detail="该 IP 今日注册次数已达上限，请明天再试")
    try:
        consume_captcha(db, payload.captcha_id, payload.captcha_code, ip, settings.captcha_max_attempts)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if find_user_by_username(db, username):
        raise HTTPException(status_code=409, detail="用户名已被占用")

    email = ""
    if payload.email.strip():
        email = _normalize_email(payload.email)
        _validate_register_email(email)
        if find_user_by_email(db, email):
            raise HTTPException(status_code=409, detail="该邮箱已被注册，请直接登录或找回密码")

    if settings.email_require_for_register:
        if not email or not payload.code.strip():
            raise HTTPException(status_code=400, detail="请先填写邮箱并获取验证码")

    # 用户名/邮箱检查通过后才消费验证码，避免用户改个用户名就浪费一条码
    if email and payload.code.strip():
        _consume_email_code(db, email, "register", payload.code)

    user = User(
        username=username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name.strip() or username,
        email=email or None,
        email_verified_at=utcnow() if email else None,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()

    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "register", f"username={username} email={_mask_email(email) if email else ''}", _client_ip(request))
    db.commit()

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": _user_payload(user),
    }


@router.post("/login")
def login(payload: LoginIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    identifier = payload.username.strip().lower()
    user = _find_login_user(db, identifier)

    if user is None or not verify_password(payload.password, user.password_hash):
        _log(db, user.id if user else None, "login_failed", f"account={identifier}", _client_ip(request))
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码错误")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")

    user.last_login_at = utcnow()
    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "login", f"account={identifier}", _client_ip(request))
    db.commit()

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": _user_payload(user),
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

    # pnvs 由阿里云生成并回传验证码；其他驱动用本地生成的 code
    effective_code = str(result.get("code") or code)

    db.add(
        PhoneCode(
            phone=phone,
            code_hash=hash_code(effective_code),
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
        "user": _user_payload(user),
        "created": created,
    }


# ---------- 邮箱：注册验证 / 验证码登录 / 绑定 / 找回密码 ----------
@router.post("/email/send")
def email_send(payload: EmailSendIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """发送邮箱验证码。

    - register：邮箱已注册直接 409，让用户去登录，不必白等一封邮件；
    - login / reset：无论邮箱是否存在都返回同样结果，避免枚举账号。
    """
    email = _normalize_email(payload.email)
    ip = _client_ip(request)

    if payload.purpose == "register":
        # 注册发码走图形验证码 + IP 限频，防止脚本绕过注册接口直接刷邮件。
        if _email_send_ip_today_count(db, ip) >= settings.email_send_ip_daily_limit:
            raise HTTPException(status_code=429, detail="该 IP 今日验证码发送次数已达上限，请明天再试")
        try:
            consume_captcha(db, payload.captcha_id, payload.captcha_code, ip, settings.captcha_max_attempts)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        _validate_register_email(email)

        if find_user_by_email(db, email):
            raise HTTPException(status_code=409, detail="该邮箱已被注册，请直接登录或找回密码")

    return _issue_email_code(db, email, payload.purpose, ip)


@router.post("/email/login")
def email_login(payload: EmailLoginIn, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """邮箱 + 验证码登录；邮箱未注册时自动建号，与手机验证码登录一致。"""
    email = _normalize_email(payload.email)
    if not settings.email_enabled:
        raise HTTPException(status_code=503, detail="邮箱服务尚未开通，请先用用户名和密码登录。")

    _consume_email_code(db, email, "login", payload.code)

    user = find_user_by_email(db, email)
    created = False
    if user is None:
        # 用户名用随机后缀，避免用邮箱前缀撞上已有账号
        username = f"e{secrets.token_hex(4)}"
        while find_user_by_username(db, username):
            username = f"e{secrets.token_hex(4)}"
        user = User(
            username=username,
            password_hash=hash_password(new_token()[:24]),  # 占位：此账号走验证码登录
            display_name=email.split("@", 1)[0][:40] or "邮箱用户",
            email=email,
            email_verified_at=utcnow(),
            last_login_at=utcnow(),
        )
        db.add(user)
        db.flush()
        created = True
    elif not user.is_active:
        db.commit()
        raise HTTPException(status_code=403, detail="账号已停用")

    # 老账号首次用邮箱码登录，等于完成了邮箱验证
    if user.email != email:
        user.email = email
    if user.email_verified_at is None:
        user.email_verified_at = utcnow()
    user.last_login_at = utcnow()

    token = new_token()
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    _log(db, user.id, "email_login", f"email={_mask_email(email)} created={int(created)}", _client_ip(request))
    db.commit()
    db.refresh(user)

    return {
        "token": token,
        "expires_in_days": SESSION_DAYS,
        "user": _user_payload(user),
        "created": created,
    }


@router.post("/email/bind/send")
def email_bind_send(
    payload: EmailBindSendIn,
    request: Request,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """给当前登录账号的新邮箱发验证码。"""
    email = _normalize_email(payload.email)
    if user.email == email and user.email_verified_at is not None:
        raise HTTPException(status_code=400, detail="这个邮箱已经绑定到当前账号")
    other = find_user_by_email(db, email)
    if other is not None and other.id != user.id:
        raise HTTPException(status_code=409, detail="该邮箱已被其他账号绑定")
    return _issue_email_code(db, email, "bind", _client_ip(request), user_id=user.id)


@router.post("/email/bind")
def email_bind(
    payload: EmailBindIn,
    request: Request,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """校验绑定邮箱的验证码并写回账号。"""
    email = _normalize_email(payload.email)
    _consume_email_code(db, email, "bind", payload.code, user_id=user.id)

    other = find_user_by_email(db, email)
    if other is not None and other.id != user.id:
        raise HTTPException(status_code=409, detail="该邮箱已被其他账号绑定")

    user.email = email
    user.email_verified_at = utcnow()
    _log(db, user.id, "email_bind", f"email={_mask_email(email)}", _client_ip(request))
    db.commit()
    db.refresh(user)
    return {"status": "ok", "email": user.email, "email_verified": True}


@router.post("/email/reset")
def email_reset(
    payload: EmailResetIn,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """邮箱验证码重置密码。成功后撤销该账号所有会话，强制重新登录。"""
    email = _normalize_email(payload.email)
    _validate_password(payload.new_password)
    if not settings.email_enabled:
        raise HTTPException(status_code=503, detail="邮箱服务尚未开通，暂时无法通过邮箱找回密码。")

    _consume_email_code(db, email, "reset", payload.code)
    user = find_user_by_email(db, email)
    if user is None:
        raise HTTPException(status_code=400, detail="该邮箱未注册或尚未验证")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")

    user.password_hash = hash_password(payload.new_password)
    db.execute(update(UserSession).where(UserSession.user_id == user.id).values(revoked=True))
    _log(db, user.id, "email_reset_password", f"email={_mask_email(email)}", _client_ip(request))
    db.commit()
    return {"status": "ok", "sessions_revoked": True}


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
        **_user_payload(user),
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }
