"""邮箱验证码发送。

与短信同样做成驱动：业务侧只关心「发一个 6 位码、多久过期、能否重发」，
换 SMTP 服务商不影响 auth.py。

驱动（EMAIL_PROVIDER）：
- none  未开通，接口明确报「未开通」，不静默成功
- smtp  标准 SMTP；465 走 SSL，587 走 STARTTLS

安全边界：
- 邮件内容只包含验证码、用途与有效期，不包含用户输入的其他文本；
- 日志只打脱敏邮箱，绝不打验证码；
- EMAIL_DEV_MODE 只有在 DEBUG=true 时才允许把验证码随响应返回，
  生产误开一个开关就等于公开任意邮箱的验证码。
"""

from __future__ import annotations

import logging
import re
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings
from app.core.usage import log_usage

logger = logging.getLogger("tax.email")

# 本地调试用的固定码；只有 email_dev_mode 才生效
DEV_FIXED_CODE = "864209"

# 常见邮箱格式：本地部分 + @ + 域名（至少一个点）。
# 不追求 RFC 5322 全语法，只挡明显错误，最终以收件服务器为准。
EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)

PURPOSE_LABEL = {
    "register": "注册验证",
    "login": "登录验证",
    "bind": "绑定邮箱",
    "reset": "重置密码",
}


class EmailError(RuntimeError):
    """发送失败。message 直接面向用户，必须是中文。"""


def normalize_email(raw: str) -> str:
    """统一小写并去掉首尾空白；格式错误抛 EmailError。"""
    value = (raw or "").strip().lower()
    if len(value) > 254 or not EMAIL_RE.match(value):
        raise EmailError("请填写正确的邮箱地址")
    return value


def mask_email(value: str) -> str:
    """只保留首字符与域名：a***@example.com。"""
    local, _, domain = value.partition("@")
    if not domain:
        return "***"
    head = local[:1] or "*"
    return f"{head}***@{domain}"


def generate_code() -> str:
    if settings.email_dev_mode:
        return DEV_FIXED_CODE
    return f"{secrets.randbelow(1_000_000):06d}"


def _driver() -> str:
    return settings.email_provider.strip().lower() or "none"


def send(to: str, code: str, purpose: str) -> dict[str, object]:
    """发送验证码。返回 {provider}，失败抛 EmailError。"""
    driver = _driver()
    started = datetime.now(timezone.utc)
    try:
        if driver == "smtp":
            _send_smtp(to, code, purpose)
            log_usage(
                kind="email",
                provider=driver,
                status="success",
                duration_ms=int((datetime.now(timezone.utc) - started).total_seconds() * 1000),
                question=purpose,
                answer_summary=mask_email(to),
            )
            return {"provider": "smtp"}
        raise EmailError("邮箱服务尚未开通，请联系管理员配置 SMTP")
    except EmailError as exc:
        log_usage(
            kind="email",
            provider=driver,
            status="fail",
            duration_ms=int((datetime.now(timezone.utc) - started).total_seconds() * 1000),
            question=purpose,
            answer_summary=mask_email(to),
            error=str(exc),
        )
        raise


def _send_smtp(to: str, code: str, purpose: str) -> None:
    host = settings.email_smtp_host.strip()
    if not host:
        raise EmailError("SMTP 服务器地址未配置")

    sender = (settings.email_smtp_from or settings.email_smtp_user).strip()
    if not sender:
        raise EmailError("发件邮箱未配置")
    if settings.email_smtp_user and not settings.email_smtp_password:
        raise EmailError("SMTP 授权码未配置")

    label = PURPOSE_LABEL.get(purpose, "邮箱验证")
    minutes = max(1, int(settings.email_code_ttl_seconds) // 60)
    msg = EmailMessage()
    msg["Subject"] = f"【{settings.email_smtp_from_name}】{label}验证码 {code}"
    msg["From"] = formataddr((settings.email_smtp_from_name, sender))
    msg["To"] = to
    msg.set_content(
        f"你在「{settings.email_smtp_from_name}」进行{label}，验证码是：\n\n"
        f"    {code}\n\n"
        f"验证码 {minutes} 分钟内有效，且只能使用一次。\n"
        "如果这不是你本人的操作，请忽略本邮件，不要把这个验证码告诉任何人。\n"
    )

    port = int(settings.email_smtp_port)
    try:
        if settings.email_smtp_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=12, context=context) as smtp:
                if settings.email_smtp_user:
                    smtp.login(settings.email_smtp_user, settings.email_smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=12) as smtp:
                smtp.ehlo()
                if settings.email_smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                if settings.email_smtp_user:
                    smtp.login(settings.email_smtp_user, settings.email_smtp_password)
                smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        # 只在日志里放脱敏地址与异常类型，避免把授权码或验证码带进日志
        logger.warning("[EMAIL-SMTP] 发送失败 to=%s err=%s", mask_email(to), exc)
        raise EmailError("邮件发送失败，请稍后重试") from exc

    logger.info("[EMAIL-SMTP] 已发送 to=%s purpose=%s", mask_email(to), purpose)


def ttl_deadline() -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=settings.email_code_ttl_seconds)


def now() -> datetime:
    return datetime.now(timezone.utc)


def cooldown_left(last_sent_at: datetime | None) -> int:
    if last_sent_at is None:
        return 0
    if last_sent_at.tzinfo is None:
        last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)
    elapsed = (now() - last_sent_at).total_seconds()
    return max(0, settings.email_resend_interval_seconds - int(elapsed))
