"""管理后台接口。

边界：
- 只允许 `User.is_admin=True` 的账号访问；普通用户 token 一律 403。
- 管理员不能删除/停用自己，避免把后台锁死。
- 列表只返回脱敏邮箱/手机号；详情才给完整联系方式与档案。
- 删除用户会清掉该账号的业务数据、会话、验证码与审计日志，
  最后再写一条管理员操作日志（操作者自己那条不删）。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentAdmin, find_user_by_username, authority
from app.core import mailer, points
from app.core.db import engine, get_db
from app.core.security import new_token, session_expiry, utcnow, verify_password
from app.core.usage import usage_overview
from app.models.qa import QaPart,QaFile,QaMessage, QaNote, QaSession
from app.models.user import (
    AuditLog,
    CalcSnapshot,
    DeductionRecord,
    EmailCode,
    HouseholdProfile,
    PhoneCode,
    PointGrant,
    PointTransaction,
    User,
    UserAction,
    UserProfile,
    UserSession,
)

router = APIRouter(prefix="/admin", tags=["admin"])


class AdminLoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=128)


class ActiveIn(BaseModel):
    active: bool


class PointsAdjustIn(BaseModel):
    delta: int = Field(ge=-1_000_000, le=1_000_000)
    reason: str = Field(default="", max_length=120)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return (request.client.host if request.client else "")[:45]


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _count(db: Session, model: Any, *conditions: Any) -> int:
    stmt = select(func.count()).select_from(model)
    for condition in conditions:
        stmt = stmt.where(condition)
    return int(db.execute(stmt).scalar_one() or 0)


def _profile_filled(profile: UserProfile | None) -> bool:
    if profile is None:
        return False
    return any(
        [
            profile.annual_income,
            profile.social_insurance,
            profile.children_count,
            profile.student_count,
            profile.elderly_count,
            profile.medical_self_paid,
            profile.pension_deposit,
            profile.has_housing_loan,
            profile.has_housing_rent,
        ]
    )


def _profile_dict(profile: UserProfile) -> dict[str, Any]:
    return {
        "annual_income": profile.annual_income,
        "social_insurance": profile.social_insurance,
        "city_tier": profile.city_tier,
        "has_housing_loan": profile.has_housing_loan,
        "has_housing_rent": profile.has_housing_rent,
        "children_count": profile.children_count,
        "student_count": profile.student_count,
        "elderly_count": profile.elderly_count,
        "is_only_child": profile.is_only_child,
        "education_level": profile.education_level,
        "medical_self_paid": profile.medical_self_paid,
        "pension_deposit": profile.pension_deposit,
        "updated_at": _iso(profile.updated_at),
    }


def _user_summary(db: Session, user: User) -> dict[str, Any]:
    profile = db.get(UserProfile, user.id)
    session_ids = select(QaSession.id).where(QaSession.user_id == user.id)
    last_audit = db.execute(
        select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(1)
    ).scalar_one_or_none()
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "email": mailer.mask_email(user.email) if user.email else None,
        "email_verified": bool(user.email_verified_at),
        "phone": (user.phone[:3] + "****" + user.phone[-4:]) if user.phone and len(user.phone) >= 11 else user.phone,
        "is_active": bool(user.is_active),
        "created_at": _iso(user.created_at),
        "last_login_at": _iso(user.last_login_at),
        "profile_filled": _profile_filled(profile),
        "last_ip": last_audit.ip if last_audit else "",
        "points_balance": points.balance_snapshot(db, user.id),
        "counts": {
            "sessions": _count(db, UserSession, UserSession.user_id == user.id, UserSession.revoked.is_(False)),
            "deductions": _count(db, DeductionRecord, DeductionRecord.user_id == user.id),
            "actions": _count(db, UserAction, UserAction.user_id == user.id),
            "snapshots": _count(db, CalcSnapshot, CalcSnapshot.user_id == user.id),
            "qa_sessions": _count(db, QaSession, QaSession.user_id == user.id),
            "qa_messages": _count(db, QaMessage, QaMessage.session_id.in_(session_ids)),
            "qa_notes": _count(db, QaNote, QaNote.user_id == user.id),
            "audit_logs": _count(db, AuditLog, AuditLog.user_id == user.id),
        },
    }


@router.post("/login")
def admin_login(payload: AdminLoginIn, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    username = payload.username.strip().lower()
    user = find_user_by_username(db, username)
    if user is None or not user.is_admin or not verify_password(payload.password, user.password_hash):
        db.add(
            AuditLog(
                user_id=user.id if user else None,
                action="admin_login_failed",
                detail=f"username={username}",
                ip=_client_ip(request),
            )
        )
        db.commit()
        raise HTTPException(status_code=401, detail="管理员账号或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="管理员账号已停用")

    authority(user, db)
    user.last_login_at = utcnow()
    token = "ops." + new_token()[:60]
    db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
    db.add(
        AuditLog(
            user_id=user.id,
            action="admin_login",
            detail=f"username={username}",
            ip=_client_ip(request),
        )
    )
    db.commit()
    return {
        "token": token,
        "expires_in_days": 14,
        "admin": {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
        },
    }


@router.get("/overview")
def admin_overview(admin: CurrentAdmin, db: Session = Depends(get_db)) -> dict[str, Any]:
    now = utcnow()
    cutoff_7d = now - timedelta(days=7)
    cutoff_30d = now - timedelta(days=30)
    non_admin = User.is_admin.is_(False)

    db_path = engine.url.database
    db_bytes = 0
    if db_path and db_path != ":memory:":
        try:
            db_bytes = Path(db_path).resolve().stat().st_size
        except OSError:
            db_bytes = 0

    recent = db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(10)).scalars().all()
    recent_users = db.execute(
        select(User).where(non_admin).order_by(User.created_at.desc()).limit(5)
    ).scalars().all()

    return {
        "server_time": _iso(now),
        "db_bytes": db_bytes,
        "users": {
            "total": _count(db, User, non_admin),
            "active": _count(db, User, non_admin, User.is_active.is_(True)),
            "new_7d": _count(db, User, non_admin, User.created_at >= cutoff_7d),
            "new_30d": _count(db, User, non_admin, User.created_at >= cutoff_30d),
            "with_email": _count(db, User, non_admin, User.email.is_not(None)),
        },
        "sessions_active": _count(db, UserSession, UserSession.revoked.is_(False)),
        "profiles_filled": _count(db, UserProfile),
        "deductions": _count(db, DeductionRecord),
        "snapshots": _count(db, CalcSnapshot),
        "qa_sessions": _count(db, QaSession),
        "qa_messages": _count(db, QaMessage),
        "qa_notes": _count(db, QaNote),
        "audit_logs": _count(db, AuditLog),
        "recent_audit": [
            {
                "id": row.id,
                "user_id": row.user_id,
                "action": row.action,
                "detail": row.detail,
                "ip": row.ip,
                "created_at": _iso(row.created_at),
            }
            for row in recent
        ],
        "recent_users": [_user_summary(db, row) for row in recent_users],
    }


@router.get("/usage")
def admin_usage(admin: CurrentAdmin) -> dict[str, Any]:
    """外部 API 用量：LLM、邮件、短信。用于成本看板与后期建模。"""
    return usage_overview()


@router.get("/users")
def admin_users(
    admin: CurrentAdmin,
    q: str = "",
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    limit = max(1, min(200, int(limit)))
    offset = max(0, int(offset))
    conditions: list[Any] = [User.is_admin.is_(False)]
    keyword = q.strip()
    if keyword:
        like = f"%{keyword}%"
        conditions.append(
            or_(
                User.username.like(like),
                User.display_name.like(like),
                User.email.like(like),
                User.phone.like(like),
            )
        )

    total = _count(db, User, *conditions)
    rows = db.execute(
        select(User).where(*conditions).order_by(User.created_at.desc()).limit(limit).offset(offset)
    ).scalars().all()
    return {
        "items": [_user_summary(db, row) for row in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/users/{user_id}")
def admin_user_detail(user_id: str, admin: CurrentAdmin, db: Session = Depends(get_db)) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None or user.is_admin:
        raise HTTPException(status_code=404, detail="用户不存在")

    profile = db.get(UserProfile, user.id)
    household = db.get(HouseholdProfile, user.id)
    declarations = db.execute(
        select(DeductionRecord).where(DeductionRecord.user_id == user.id).order_by(DeductionRecord.item_code)
    ).scalars().all()
    snapshots = db.execute(
        select(CalcSnapshot)
        .where(CalcSnapshot.user_id == user.id)
        .order_by(CalcSnapshot.created_at.desc())
        .limit(12)
    ).scalars().all()
    qa_sessions = db.execute(
        select(QaSession).where(QaSession.user_id == user.id).order_by(QaSession.updated_at.desc()).limit(20)
    ).scalars().all()
    audit_rows = db.execute(
        select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(30)
    ).scalars().all()
    session_rows = db.execute(
        select(UserSession).where(UserSession.user_id == user.id).order_by(UserSession.created_at.desc()).limit(20)
    ).scalars().all()

    return {
        **_user_summary(db, user),
        "email": user.email,
        "phone": user.phone,
        "points": points.points_overview(db, user.id, grant_daily=False),
        "profile": _profile_dict(profile) if profile else None,
        "declarations": [
            {
                "item_code": row.item_code,
                "monthly_amount": row.monthly_amount,
                "months": row.months,
                "declared": row.declared,
                "updated_at": _iso(row.updated_at),
            }
            for row in declarations
        ],
        "household": json.loads(household.payload) if household and household.payload else None,
        "snapshots": [
            {
                "id": row.id,
                "period": row.period,
                "kind": row.kind,
                "grade": row.grade,
                "final_score": row.final_score,
                "refundable": row.refundable,
                "estimated_loss": row.estimated_loss,
                "net_cash": row.net_cash,
                "refund_eligible": row.refund_eligible,
                "created_at": _iso(row.created_at),
            }
            for row in snapshots
        ],
        "qa_sessions": [
            {
                "id": row.id,
                "title": row.title,
                "updated_at": _iso(row.updated_at),
                "messages": _count(db, QaMessage, QaMessage.session_id == row.id),
            }
            for row in qa_sessions
        ],
        "audit_logs": [
            {
                "action": row.action,
                "detail": row.detail,
                "ip": row.ip,
                "created_at": _iso(row.created_at),
            }
            for row in audit_rows
        ],
        "sessions": [
            {
                "created_at": _iso(row.created_at),
                "expires_at": _iso(row.expires_at),
                "revoked": row.revoked,
            }
            for row in session_rows
        ],
    }


@router.post("/users/{user_id}/points")
def admin_adjust_points(
    user_id: str,
    payload: PointsAdjustIn,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """管理员给用户加分/扣分。正数加分，负数扣分。"""
    user = db.get(User, user_id)
    if user is None or user.is_admin:
        raise HTTPException(status_code=404, detail="用户不存在")
    try:
        balance = points.admin_adjust_points(db, user.id, payload.delta, payload.reason, admin.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.add(
        AuditLog(
            user_id=admin.id,
            action="admin_adjust_points",
            detail=f"target={user.username} delta={payload.delta} reason={payload.reason[:80]}",
            ip=_client_ip(request),
        )
    )
    db.commit()
    return {"user_id": user.id, "delta": payload.delta, "balance": balance}


@router.post("/users/{user_id}/active")
def admin_set_active(
    user_id: str,
    payload: ActiveIn,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None or user.is_admin:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.is_active = bool(payload.active)
    if not user.is_active:
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.add(
        AuditLog(
            user_id=admin.id,
            action="admin_set_active",
            detail=f"target={user.username} active={int(user.is_active)}",
            ip=_client_ip(request),
        )
    )
    db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.delete("/users/{user_id}")
def admin_delete_user(
    user_id: str,
    request: Request,
    admin: CurrentAdmin,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None or user.is_admin:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="不能删除当前管理员")

    username = user.username
    email = user.email
    phone = user.phone
    profile = db.get(UserProfile, user.id)
    had_profile = _profile_filled(profile)

    db.execute(delete(QaPart).where(QaPart.file_id.in_(select(QaFile.id).where(QaFile.user_id==user.id))))
    db.execute(delete(QaFile).where(QaFile.user_id==user.id))
    qa_ids = select(QaSession.id).where(QaSession.user_id == user.id)
    db.execute(delete(QaMessage).where(QaMessage.session_id.in_(qa_ids)))
    db.execute(delete(QaNote).where(QaNote.user_id == user.id))
    db.execute(delete(QaSession).where(QaSession.user_id == user.id))

    code_conditions = [EmailCode.user_id == user.id]
    if email:
        code_conditions.append(EmailCode.email == email)
    db.execute(delete(EmailCode).where(or_(*code_conditions)))
    if phone:
        db.execute(delete(PhoneCode).where(PhoneCode.phone == phone))

    db.execute(delete(AuditLog).where(AuditLog.user_id == user.id))
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(delete(DeductionRecord).where(DeductionRecord.user_id == user.id))
    db.execute(delete(UserAction).where(UserAction.user_id == user.id))
    db.execute(delete(CalcSnapshot).where(CalcSnapshot.user_id == user.id))
    db.execute(delete(HouseholdProfile).where(HouseholdProfile.user_id == user.id))
    db.execute(delete(PointTransaction).where(PointTransaction.user_id == user.id))
    db.execute(delete(PointGrant).where(PointGrant.user_id == user.id))
    db.execute(delete(UserProfile).where(UserProfile.user_id == user.id))
    db.delete(user)

    # 删除动作本身要留痕，但留的是操作者（管理员）的日志
    db.add(
        AuditLog(
            user_id=admin.id,
            action="admin_delete_user",
            detail=f"target={username} id={user_id} profile_filled={int(had_profile)}",
            ip=_client_ip(request),
        )
    )
    db.commit()
    return {"deleted": user_id, "username": username}



@router.post("/users/{user_id}/revoke")
def revoke_sessions(user_id: str, request: Request, admin: CurrentAdmin, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None or user.is_admin:
        raise HTTPException(404, "用户不存在")
    result = db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.add(AuditLog(user_id=admin.id, action="admin_revoke_sessions",
                    detail=f"target={user.id} count={result.rowcount}", ip=_client_ip(request)))
    db.commit()
    return {"count": result.rowcount}
