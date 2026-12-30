"""政策问答：会话内多轮追问、财税测算、消息与笔记。

会话落库后，同一账号在手机和电脑上能看到同一份历史。
隔离靠 user_id：列表与会话详情都先校验归属，别人的会话一律当"不存在"处理（404），
不用 403——避免通过状态码探测出别处存在哪些会话。
"""

from __future__ import annotations

import json
import subprocess
from io import BytesIO
from pathlib import Path
from typing import Annotated, Any

from agents.fiscal.dialog import respond
from agents.fiscal.facts import FIELDS, extract
from agents.fiscal.plan import CATALOG, VERSION, intent
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser
from app.api.deps import Deps
from app.api.v1 import qa_files
from app.api.v1.reader import brief, related
from app.api.v1.studio_media import office_preview
from app.core import points
from app.core.db import get_db
from app.core.security import utcnow
from app.models.qa import QaMessage, QaNote, QaSession, QaSignal
from app.schemas.requests import QARequest

router = APIRouter(prefix="/qa", tags=["qa"])

router.include_router(qa_files.router)
DB = Annotated[Session, Depends(get_db)]


class SessionIn(BaseModel):
    title: str = Field(default="新的对话", max_length=60)


class MessageIn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    text: str = Field(default="", max_length=8000)
    answer: dict[str, Any] | None = None


class NoteIn(BaseModel):
    session_id: str = Field(max_length=32)
    message_id: str = Field(max_length=32)
    text: str = Field(default="", max_length=16000)
    doc_no: str = Field(default="", max_length=80)


def _own(db: Session, user_id: str, session_id: str) -> QaSession:
    row = db.get(QaSession, session_id)
    if row is None or row.user_id != user_id:
        raise HTTPException(status_code=404, detail="会话不存在")
    return row


def _msg_out(m: QaMessage) -> dict[str, Any]:
    return {
        "id": m.id,
        "role": m.role,
        "text": m.text,
        "answer": json.loads(m.answer_json) if m.answer_json else None,
        "created_at": m.created_at.isoformat(),
    }


def _session_out(db: Session, s: QaSession) -> dict[str, Any]:
    msgs = (
        db.execute(
            select(QaMessage)
            .where(QaMessage.session_id == s.id)
            .order_by(QaMessage.created_at)
        )
        .scalars()
        .all()
    )
    return {
        "id": s.id,
        "title": s.title,
        "updated_at": s.updated_at.isoformat(),
        "msgs": [_msg_out(m) for m in msgs],
    }


@router.get("/points")
def qa_points(user: CurrentUser, db: DB) -> dict[str, Any]:
    """当前用户的问答积分。每日 150 积分需要手动领取，不会自动到账。"""
    info = points.get_points_info(db, user.id)
    return {
        "balance": info.balance,
        "daily_grant": info.daily_grant,
        "expire_days": info.expire_days,
        "points_per_cny": info.points_per_cny,
        "daily_value_cny": info.daily_value_cny,
        "next_expire_at": info.next_expire_at,
        "can_claim_today": info.can_claim_today,
        "claimed_today": info.claimed_today,
    }


@router.post("/points/claim")
def qa_claim_points(user: CurrentUser, db: DB) -> dict[str, Any]:
    """手动领取今日 150 积分；同一天重复调用不会重复发放。"""
    claimed, info = points.claim_daily_points(db, user.id)
    return {
        "claimed": claimed,
        "balance": info.balance,
        "daily_grant": info.daily_grant,
        "expire_days": info.expire_days,
        "points_per_cny": info.points_per_cny,
        "daily_value_cny": info.daily_value_cny,
        "next_expire_at": info.next_expire_at,
        "can_claim_today": info.can_claim_today,
        "claimed_today": info.claimed_today,
        "message": "已领取今日积分" if claimed else "今日积分已领取过",
    }


@router.post("/ask")
def ask(req: QARequest, deps: Deps, user: CurrentUser, db: DB) -> dict[str, Any]:
    """政策问答。要求登录并按当次模型成本扣积分。"""
    previous = {}
    history = []
    session = None
    if req.session_id:
        session = _own(db, user.id, req.session_id)
        msgs = db.scalars(
            select(QaMessage)
            .where(QaMessage.session_id == session.id)
            .order_by(QaMessage.created_at.desc())
            .limit(10)
        ).all()
        if req.message_id:
            if (
                not msgs
                or msgs[0].id != req.message_id
                or msgs[0].role != "user"
                or msgs[0].text != req.question
            ):
                raise HTTPException(409, "会话已更新，请刷新后继续")
            msgs = msgs[1:]
        for m in msgs:
            if m.role == "assistant" and m.answer_json:
                flow = json.loads(m.answer_json).get("workflow")
                if not isinstance(flow, dict) or not flow.get("route"):
                    break
                if flow["route"] != "policy":
                    if not history:
                        previous = flow
                    break
            elif m.role == "user":
                history.insert(0, m.text[:500])
    info = points.get_points_info(db, user.id)
    policy = (
        bool(req.file_ids)
        or req.mode == "policy"
        or (
            req.mode == "auto"
            and intent(req.question, previous.get("route")) == "policy"
        )
    )
    if info.balance <= 0 and policy:
        if info.can_claim_today:
            raise HTTPException(
                status_code=402,
                detail="今日积分尚未领取，请先在政策问答页点击「领取今日 150 积分」",
            )
        raise HTTPException(
            status_code=402,
            detail="积分不足：每日可手动领取 150 积分，7 天有效；请明天再来或联系管理员增加积分",
        )

    try:
        matches = related(db, req.question) if policy else []
        context = [dict(brief(item), summary=item.excerpt[:620]) for item in matches]
        if req.file_ids:
            if (
                req.mode not in ("auto", "policy")
                or req.facts is not None
                or req.confirm
            ):
                raise HTTPException(422, "资料解读与确认测算请分两步进行")
            body, usage = qa_files.analyze(db, user.id, req, deps, history)
        else:
            body, usage = respond(deps, req, previous, history, context)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="本次问答未完成，请核对资料或稍后重试"
        ) from exc

    # 只在真正调用模型并产生成本时扣分；降级回答不扣分。
    if usage.get("cost_cny", 0) > 0:
        points.charge_qa(db, user.id, float(usage["cost_cny"]), ref=usage.get("status"))
    body["references"] = [brief(item) for item in matches]
    body["points"] = points.get_points_info(db, user.id).balance
    flow = body["workflow"]
    if session and req.message_id:
        if not db.scalar(
            select(QaSession.id).where(
                QaSession.id == session.id, QaSession.user_id == user.id
            )
        ):
            raise HTTPException(404, "会话不存在")
        msg = QaMessage(
            session_id=session.id,
            role="assistant",
            text=body["conclusion"],
            answer_json=json.dumps(body, ensure_ascii=False),
        )
        db.add(msg)
        session.updated_at = utcnow()
        db.add(
            QaSignal(
                version=VERSION,
                route=flow["route"],
                state=flow["status"],
                gaps=",".join(flow.get("missing", []))[:500],
            )
        )
        db.commit()
        body["saved"] = {"id": msg.id, "created_at": msg.created_at.isoformat()}
    return body


@router.get("/capabilities")
def capabilities(user: CurrentUser):
    return {
        "version": VERSION,
        "fields": FIELDS,
        "nodes": [
            {"id": k, "name": x[0], "after": x[3].split()} for k, x in CATALOG.items()
        ],
    }


@router.post("/extract")
def parse_material(file: UploadFile, user: CurrentUser):
    ext = Path(file.filename or "").suffix.lower()
    data = file.file.read(8 * 1024**2 + 1)
    if len(data) > 8 * 1024**2:
        raise HTTPException(413, "单份识别材料请控制在 8 MB 以内")
    if ext == ".pdf":
        try:
            cmd = [
                "pdftotext",
                "-f",
                "1",
                "-l",
                "12",
                "-layout",
                "-enc",
                "UTF-8",
                "-",
                "-",
            ]
            text = (
                subprocess.run(
                    cmd,
                    input=data,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=6,
                    check=True,
                )
                .stdout[:250000]
                .decode("utf8", "ignore")
            )
        except (OSError, subprocess.SubprocessError):
            raise HTTPException(422, "无法读取 PDF，请将所需页面转成图片识别") from None
    elif ext in {".docx", ".xlsx", ".pptx"}:
        text = office_preview(BytesIO(data), file.filename)
    elif ext in {".txt", ".csv"}:
        text = data[:250000].decode("utf8", "replace")
    else:
        raise HTTPException(415, "请使用 PDF、DOCX、XLSX、PPTX、TXT 或 CSV")
    values = extract(text[:50000])
    if not values:
        raise HTTPException(
            422, "未识别到匹配字段。扫描版 PDF 可将对应页转为图片识别。"
        )
    return {"values": values}


# ---------- 会话 ----------
@router.get("/sessions")
def list_sessions(user: CurrentUser, db: DB) -> dict[str, Any]:
    rows = (
        db.execute(
            select(QaSession)
            .where(QaSession.user_id == user.id)
            .order_by(QaSession.updated_at.desc())
        )
        .scalars()
        .all()
    )
    return {"items": [_session_out(db, s) for s in rows]}


@router.post("/sessions")
def create_session(payload: SessionIn, user: CurrentUser, db: DB) -> dict[str, Any]:
    row = QaSession(user_id=user.id, title=payload.title.strip() or "新的对话")
    db.add(row)
    db.commit()
    db.refresh(row)
    return _session_out(db, row)


@router.get("/sessions/{session_id}")
def get_session(session_id: str, user: CurrentUser, db: DB) -> dict[str, Any]:
    return _session_out(db, _own(db, user.id, session_id))


@router.post("/sessions/{session_id}/title")
def rename_session(session_id: str, payload: SessionIn, user: CurrentUser, db: DB):
    row = _own(db, user.id, session_id)
    row.title = payload.title.strip() or "新的对话"
    db.commit()
    return {"title": row.title}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str, user: CurrentUser, db: DB) -> dict[str, Any]:
    row = _own(db, user.id, session_id)
    # SQLite 默认不启用外键，级联删必须显式写
    db.execute(delete(QaMessage).where(QaMessage.session_id == row.id))
    db.execute(
        delete(QaNote).where(QaNote.session_id == row.id, QaNote.user_id == user.id)
    )
    db.delete(row)
    db.commit()
    return {"deleted": session_id}


@router.post("/sessions/{session_id}/messages")
def add_message(
    session_id: str, payload: MessageIn, user: CurrentUser, db: DB
) -> dict[str, Any]:
    row = _own(db, user.id, session_id)
    if payload.answer and "workflow" in payload.answer:
        raise HTTPException(422, "测算记录由服务器生成")
    msg = QaMessage(
        session_id=row.id,
        role=payload.role,
        text=payload.text,
        answer_json=json.dumps(payload.answer, ensure_ascii=False)
        if payload.answer
        else None,
    )
    db.add(msg)
    # 首条用户提问顺带把会话标题改掉，列表里才认得出是哪一次对话
    if payload.role == "user" and row.title == "新的对话" and payload.text.strip():
        row.title = payload.text.strip()[:18]
    row.updated_at = utcnow()
    db.commit()
    db.refresh(msg)
    return _msg_out(msg)


# ---------- 笔记 ----------
@router.get("/notes")
def list_notes(user: CurrentUser, db: DB) -> dict[str, Any]:
    rows = (
        db.execute(
            select(QaNote)
            .where(QaNote.user_id == user.id)
            .order_by(QaNote.created_at.desc())
        )
        .scalars()
        .all()
    )
    return {
        "items": [
            {
                "id": n.id,
                "session_id": n.session_id,
                "message_id": n.message_id,
                "text": n.text,
                "doc_no": n.doc_no,
                "created_at": n.created_at.isoformat(),
            }
            for n in rows
        ]
    }


@router.post("/notes")
def add_note(payload: NoteIn, user: CurrentUser, db: DB) -> dict[str, Any]:
    _own(db, user.id, payload.session_id)
    # 同一条回答只存一次，重复点击不产生多条
    exists = db.execute(
        select(QaNote).where(
            QaNote.user_id == user.id, QaNote.message_id == payload.message_id
        )
    ).scalar_one_or_none()
    if exists is not None:
        return {
            "id": exists.id,
            "session_id": exists.session_id,
            "message_id": exists.message_id,
            "text": exists.text,
            "doc_no": exists.doc_no,
            "created_at": exists.created_at.isoformat(),
        }
    note = QaNote(
        user_id=user.id,
        session_id=payload.session_id,
        message_id=payload.message_id,
        text=payload.text,
        doc_no=payload.doc_no,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "session_id": note.session_id,
        "message_id": note.message_id,
        "text": note.text,
        "doc_no": note.doc_no,
        "created_at": note.created_at.isoformat(),
    }


@router.delete("/notes/{note_id}")
def delete_note(note_id: str, user: CurrentUser, db: DB) -> dict[str, Any]:
    note = db.get(QaNote, note_id)
    if note is None or note.user_id != user.id:
        raise HTTPException(status_code=404, detail="笔记不存在")
    db.delete(note)
    db.commit()
    return {"deleted": note_id}
