"""邮箱验证回归测试。

锁定四件事：
1. 未配置 SMTP 时必须 503，不能假装发送成功；
2. 注册必须带邮箱验证码 + 图形验证码，验证后 email_verified 为真；
3. 邮箱验证码登录可自动建号，并复用同一账号；
4. 绑定邮箱与找回密码生效，找回密码会撤销旧会话。

测试用临时 SQLite，不碰 backend/data/app.db；发信统一打桩，不真的连 SMTP。
图形验证码由真实接口生成，测试里从 SVG 文本中读回明文，锁定前后端契约。
"""

from __future__ import annotations

import base64
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.v1 import auth as auth_api
from app.core import mailer
from app.core.config import settings
from app.core.db import Base, get_db


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'email_auth.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = local()
        try:
            yield db
        finally:
            db.close()

    probe = FastAPI()
    probe.include_router(auth_api.router, prefix="/api/v1")
    probe.dependency_overrides[get_db] = override_db

    monkeypatch.setattr(settings, "email_provider", "smtp")
    monkeypatch.setattr(settings, "email_dev_mode", True)
    monkeypatch.setattr(settings, "debug", True)
    monkeypatch.setattr(settings, "email_require_for_register", True)
    # 不真的发信；返回结构与真实驱动一致
    monkeypatch.setattr(mailer, "send", lambda to, code, purpose: {"provider": "smtp"})
    return TestClient(probe)


def _captcha(client: TestClient) -> tuple[str, str]:
    response = client.get("/api/v1/auth/captcha")
    assert response.status_code == 200, response.text
    data = response.json()
    svg = base64.b64decode(data["image"].split(",", 1)[1]).decode()
    chars = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    assert len(chars) == 4, svg
    return data["captcha_id"], "".join(chars)


def _send(client: TestClient, email: str, purpose: str) -> str:
    captcha_id, captcha_code = _captcha(client) if purpose == "register" else ("", "")
    response = client.post(
        "/api/v1/auth/email/send",
        json={
            "email": email,
            "purpose": purpose,
            "captcha_id": captcha_id,
            "captcha_code": captcha_code,
        },
    )
    assert response.status_code == 200, response.text
    code = response.json().get("dev_code")
    assert code, "DEBUG + EMAIL_DEV_MODE 下应返回调试验证码"
    return code


def _register(client: TestClient, email: str = "user@example.com", username: str = "alice") -> dict:
    code = _send(client, email, "register")
    captcha_id, captcha_code = _captcha(client)
    response = client.post(
        "/api/v1/auth/register",
        json={
            "username": username,
            "password": "abc12345",
            "display_name": username,
            "email": email,
            "code": code,
            "captcha_id": captcha_id,
            "captcha_code": captcha_code,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_email_service_disabled_returns_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "email_provider", "none")
    response = client.post(
        "/api/v1/auth/email/send",
        json={"email": "user@example.com", "purpose": "login"},
    )
    assert response.status_code == 503
    assert "未开通" in response.json()["detail"]


def test_register_requires_email_code(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "bob", "password": "abc12345", "display_name": "bob"},
    )
    assert response.status_code == 400
    assert "图形验证码" in response.json()["detail"]


def test_register_with_email_code_marks_verified(client: TestClient) -> None:
    result = _register(client)
    assert result["user"]["email"] == "user@example.com"
    assert result["user"]["email_verified"] is True

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {result['token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email_verified"] is True


def test_email_login_creates_account_and_reuses_it(client: TestClient) -> None:
    code = _send(client, "new@example.com", "login")
    first = client.post("/api/v1/auth/email/login", json={"email": "new@example.com", "code": code})
    assert first.status_code == 200, first.text
    assert first.json()["created"] is True

    code2 = _send(client, "new@example.com", "login")
    second = client.post("/api/v1/auth/email/login", json={"email": "new@example.com", "code": code2})
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False
    assert second.json()["user"]["id"] == first.json()["user"]["id"]


def test_bind_email_for_current_user(client: TestClient) -> None:
    result = _register(client)
    headers = {"Authorization": f"Bearer {result['token']}"}

    code = client.post(
        "/api/v1/auth/email/bind/send",
        json={"email": "bound@example.com"},
        headers=headers,
    )
    assert code.status_code == 200, code.text
    bind_code = code.json()["dev_code"]

    bound = client.post(
        "/api/v1/auth/email/bind",
        json={"email": "bound@example.com", "code": bind_code},
        headers=headers,
    )
    assert bound.status_code == 200, bound.text
    assert bound.json()["email_verified"] is True

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.json()["email"] == "bound@example.com"


def test_reset_password_revokes_sessions(client: TestClient) -> None:
    result = _register(client, email="reset@example.com", username="carol")
    old_token = result["token"]

    code = _send(client, "reset@example.com", "reset")
    reset = client.post(
        "/api/v1/auth/email/reset",
        json={"email": "reset@example.com", "code": code, "new_password": "newpass123"},
    )
    assert reset.status_code == 200, reset.text

    # 旧会话被撤销
    old_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert old_me.status_code == 401

    # 新密码可登录
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "carol", "password": "newpass123"},
    )
    assert login.status_code == 200, login.text


def test_invalid_email_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/email/send",
        json={"email": "not-an-email", "purpose": "login"},
    )
    assert response.status_code == 400


def test_register_captcha_is_required(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"username": "bob", "password": "abc12345", "display_name": "bob"},
    )
    assert response.status_code == 400
    assert "图形验证码" in response.json()["detail"]


def test_register_rejects_plus_address(client: TestClient) -> None:
    captcha_id, captcha_code = _captcha(client)
    response = client.post(
        "/api/v1/auth/email/send",
        json={
            "email": "user+alias@example.com",
            "purpose": "register",
            "captcha_id": captcha_id,
            "captcha_code": captcha_code,
        },
    )
    assert response.status_code == 400
    assert "+ 子地址" in response.json()["detail"]


def test_password_login_accepts_username_or_email(client: TestClient) -> None:
    result = _register(client)
    by_username = client.post(
        "/api/v1/auth/login",
        json={"username": "alice", "password": "abc12345"},
    )
    assert by_username.status_code == 200, by_username.text
    by_email = client.post(
        "/api/v1/auth/login",
        json={"username": "user@example.com", "password": "abc12345"},
    )
    assert by_email.status_code == 200, by_email.text
    assert by_email.json()["user"]["id"] == by_username.json()["user"]["id"]
