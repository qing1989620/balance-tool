"""The browser never receives service credentials or a shell."""
from datetime import timedelta
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentAdmin, get_user_session
from app.core.db import get_db
from app.core.security import utcnow, verify_password
from app.models.user import AuditLog, UserSession

router = APIRouter(prefix="/admin/ops", tags=["admin"])
SOCKET = "/run/tax-agent/ops.sock"
UserLogin = Annotated[UserSession, Depends(get_user_session)]
DB = Annotated[Session, Depends(get_db)]


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=240)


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
    return admin.id


Operator = Annotated[str, Depends(_operator)]


@router.get("/state")
def state(actor: Operator):
    return _bridge("state", actor)


@router.post("/chat")
def chat(actor: Operator, command: Command):
    return _bridge("chat", actor, message=command.message.strip())


@router.post("/decide")
def decide(actor: Operator, admin: CurrentAdmin, payload: Decision, request: Request, db: DB):
    if payload.decision == "approve":
        failed = db.scalar(select(func.count()).select_from(AuditLog).where(
            AuditLog.user_id == actor, AuditLog.action == "ops_bad_password",
            AuditLog.created_at >= utcnow() - timedelta(minutes=5)))
        if failed and failed >= 5:
            raise HTTPException(429, "验证失败次数过多，请在五分钟后重试")
        if not payload.password or not verify_password(payload.password.get_secret_value(), admin.password_hash):
            db.add(AuditLog(user_id=actor, action="ops_bad_password", detail=payload.request_id,
                            ip=request.client.host if request.client else ""))
            db.commit()
            raise HTTPException(403, "请重新核对管理员密码")
    db.add(AuditLog(user_id=actor, action="ops_" + payload.decision, detail=payload.request_id,
                    ip=request.client.host if request.client else ""))
    db.commit()
    return _bridge("decide", actor, request_id=payload.request_id, decision=payload.decision)
