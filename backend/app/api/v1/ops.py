"""The browser never receives service credentials or a shell."""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentAdmin, get_user_session
from app.api.v1 import ops_agent
from app.core.db import get_db
from app.core.security import utcnow, verify_password
from app.models.user import AuditLog, UserSession

router = APIRouter(prefix="/admin/ops", tags=["admin"])
SOCKET = "/run/tax-agent/ops.sock"
UserLogin = Annotated[UserSession, Depends(get_user_session)]
DB = Annotated[Session, Depends(get_db)]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=1200)


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: Literal["read", "platform", "host"]
    password: SecretStr | None = None


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    request_id: str = Field(pattern=r"^[a-f0-9]{24}$")
    password: SecretStr | None = None


def _bridge(path: str, actor: str, **body):
    if not Path(SOCKET).is_socket():
        raise HTTPException(503, "运维服务尚未连接，其他管理功能可正常使用")
    try:
        with httpx.Client(transport=httpx.HTTPTransport(uds=SOCKET), timeout=16) as client:
            result = client.post("http://localhost/" + path, json={"actor": actor, **body})
            data = result.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "运维服务暂不可用，请刷新任务记录，勿重复提交") from exc
    if result.status_code != 200:
        raise HTTPException(result.status_code, data.get("error", "操作未完成"))
    return data


def _operator(admin: CurrentAdmin, login: UserLogin, response: Response) -> str:
    response.headers["Cache-Control"] = "no-store"
    if not login.token.startswith("ops."):
        raise HTTPException(403, "请退出并从管理后台重新登录，以启用运维权限")
    return admin.id + "_" + sha256(login.token.encode()).hexdigest()[:24]


Operator = Annotated[str, Depends(_operator)]


@router.get("/state")
def state(actor: Operator):
    data = _bridge("state", actor)
    return {**data, "model": ops_agent.configured(),
            "modelName": ops_agent.settings.llm_model if ops_agent.configured() else ""}


@router.post("/chat")
def chat(actor: Operator, command: Command):
    message = command.message.strip()
    if message.startswith("/"):
        return _bridge("chat", actor, message=message)
    return ops_agent.respond(actor, message, _bridge)


@router.post("/clear")
def clear(actor: Operator):
    ops_agent.clear(actor)
    return {"text": "对话已清除，任务和审批记录保留。"}


def _verify(admin, password, request, db, detail):
    failed = db.scalar(select(func.count()).select_from(AuditLog).where(
        AuditLog.user_id == admin.id, AuditLog.action == "ops_bad_password",
        AuditLog.created_at >= utcnow() - timedelta(minutes=5)))
    if failed and failed >= 5:
        raise HTTPException(429, "验证失败次数过多，请在五分钟后重试")
    if not password or not verify_password(password.get_secret_value(), admin.password_hash):
        db.add(AuditLog(user_id=admin.id, action="ops_bad_password", detail=detail,
                        ip=request.client.host if request.client else ""))
        db.commit()
        raise HTTPException(403, "请重新核对管理员密码")


@router.post("/scope")
def scope(actor: Operator, admin: CurrentAdmin, payload: Scope, request: Request, db: DB):
    if payload.level != "read":
        _verify(admin, payload.password, request, db, payload.level)
    db.add(AuditLog(user_id=admin.id, action="ops_scope", detail=payload.level,
                    ip=request.client.host if request.client else ""))
    db.commit()
    return _bridge("scope", actor, level=payload.level)


@router.post("/decide")
def decide(actor: Operator, admin: CurrentAdmin, payload: Decision, request: Request, db: DB):
    if payload.decision == "approve":
        _verify(admin, payload.password, request, db, payload.request_id)
    db.add(AuditLog(user_id=admin.id, action="ops_" + payload.decision, detail=payload.request_id,
                    ip=request.client.host if request.client else ""))
    db.commit()
    return _bridge("decide", actor, request_id=payload.request_id, decision=payload.decision)
