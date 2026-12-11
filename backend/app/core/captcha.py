"""图形验证码。

为什么要做：注册页是最容易被脚本刷的入口。图形验证码不是绝对安全，
但能把绝大多数"无脑 curl 刷号"挡在门外，配合 IP 限频和一次性消费，
可以让刷号成本明显提高。

设计：
- 服务端只存 hash，不存明文；
- 验证码一次性消费，用过即废；
- 只允许固定长度、固定字符集，避免大小写和易混字符造成用户困扰。
"""

from __future__ import annotations

import base64
import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import hash_code, utcnow
from app.models.user import CaptchaCode

# 去掉 0/O/1/I/L 这类容易看混的字符
CAPTCHA_CHARS = "2346789ABCDEFGHJKMNPQRSTUVWXYZ"
CAPTCHA_LEN = 4


def _random_code() -> str:
    return "".join(secrets.choice(CAPTCHA_CHARS) for _ in range(CAPTCHA_LEN))


def _svg(code: str) -> str:
    """生成一个轻微干扰但人眼可读的 SVG 图形验证码。"""
    height = 56
    width = 150
    chars = list(code)
    lines = []
    for i, ch in enumerate(chars):
        x = 18 + i * 32
        y = 36 + secrets.randbelow(8) - 4
        rotate = secrets.randbelow(14) - 7
        fill = ["#1E4FA8", "#0E3F8C", "#3D7BD9"][secrets.randbelow(3)]
        lines.append(
            f'<text x="{x}" y="{y}" font-size="26" font-weight="700" fill="{fill}" '
            f'transform="rotate({rotate} {x} {y})" font-family="sans-serif">{ch}</text>'
        )
    for _ in range(6):
        x1 = secrets.randbelow(width)
        y1 = secrets.randbelow(height)
        x2 = secrets.randbelow(width)
        y2 = secrets.randbelow(height)
        lines.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#D6DCE5" stroke-width="1" opacity="0.7" />'
        )
    for _ in range(10):
        cx = secrets.randbelow(width)
        cy = secrets.randbelow(height)
        r = 1 + secrets.randbelow(3)
        lines.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#E8EFF8" opacity="0.8" />')

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<rect width="{width}" height="{height}" fill="#FFFFFF"/>'
        + "".join(lines)
        + "</svg>"
    )


def issue_captcha(db: Session, ip: str, ttl_seconds: int) -> dict[str, Any]:
    """生成并落库一个图形验证码，返回 {captcha_id, image, expires_in}。"""
    code = _random_code()
    expires_at = utcnow() + timedelta(seconds=ttl_seconds)
    captcha_id = secrets.token_hex(16)
    image = _svg(code)
    db.add(
        CaptchaCode(
            id=captcha_id,
            code_hash=hash_code(code),
            expires_at=expires_at,
            ip=ip,
        )
    )
    db.commit()
    return {
        "captcha_id": captcha_id,
        "image": "data:image/svg+xml;base64," + base64.b64encode(image.encode()).decode(),
        "expires_in": ttl_seconds,
    }


def consume_captcha(db: Session, captcha_id: str, code: str, ip: str, max_attempts: int) -> None:
    """校验并消费图形验证码；失败抛 ValueError，接口层转成用户友好的 400。"""
    raw_id = (captcha_id or "").strip()
    raw_code = (code or "").strip().upper()
    if not raw_id or not raw_code:
        raise ValueError("请填写图形验证码")

    row = db.get(CaptchaCode, raw_id)
    if row is None or row.used_at is not None:
        raise ValueError("图形验证码已失效，请刷新后重试")
    if row.attempts >= max_attempts:
        raise ValueError("图形验证码尝试次数过多，请刷新后重试")
    expires_at = row.expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=utcnow().tzinfo)
    if expires_at and expires_at < utcnow():
        raise ValueError("图形验证码已过期，请刷新后重试")
    if row.ip and ip and row.ip != ip:
        raise ValueError("图形验证码校验失败，请刷新后重试")

    from app.core.security import verify_code  # noqa: PLC0415

    if not verify_code(raw_code, row.code_hash):
        row.attempts += 1
        db.commit()
        raise ValueError("图形验证码不正确")

    row.used_at = utcnow()
