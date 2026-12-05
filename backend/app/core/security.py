"""密码哈希与会话令牌。

密码：scrypt（标准库），不引 bcrypt/passlib。参数 n=2^14 约 20ms/次，
对登录场景足够，且能抵抗 GPU 暴力破解。
会话：随机 32 字节 token 存库，可随时撤销；不用 JWT，避免无法失效的问题。
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
TOKEN_BYTES = 32
SESSION_DAYS = 14


def hash_password(password: str) -> str:
    """返回 `salt$hash`，salt 与 hash 均为 hex。"""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32
    )
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    actual = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_code(code: str) -> str:
    """验证码哈希：与密码同一套 scrypt。

    验证码只有 6 位，若存明文或裸 sha256，拿到库就等于拿到登录权；
    加盐 + scrypt 让离线爆破成本回到"每位候选都要算一次 scrypt"。
    """
    return hash_password(code)


def verify_code(code: str, stored: str) -> bool:
    return verify_password(code, stored)


def session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
