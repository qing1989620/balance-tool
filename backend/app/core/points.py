"""政策问答积分。

规则：
- 每日赠送 150 积分，7 天后过期；
- 150 积分 ≈ DeepSeek ¥0.30 API 成本（1 元 = 500 积分）；
- 问答按当次 tokens 估算成本换算积分扣除，先到期先扣；
- 管理员可以给某个用户加分或扣分，并写流水。

为什么要按批次（grant）记账：每天赠送的积分到期时间不同，
只存一个总余额无法处理"先扣快到期的那批"。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import utcnow
from app.models.user import PointGrant, PointTransaction

CN_TZ = timezone(timedelta(hours=8))


@dataclass
class PointInfo:
    balance: int
    daily_grant: int
    expire_days: int
    points_per_cny: float
    daily_value_cny: float
    next_expire_at: str | None


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _expire_sort_key(grant: PointGrant) -> tuple[Any, ...]:
    expires = _as_utc(grant.expires_at) if grant.expires_at else None
    # 先扣最早到期的；永不过期的管理员积分放最后
    return (expires is None, expires or datetime.max.replace(tzinfo=timezone.utc), _as_utc(grant.created_at))


def _settle(db: Session, user_id: str, now: datetime | None = None) -> tuple[list[PointGrant], int]:
    """把已过期批次清零，返回 (可用批次, 当前余额)。"""
    now = now or utcnow()
    rows = (
        db.execute(
            select(PointGrant)
            .where(PointGrant.user_id == user_id, PointGrant.remaining > 0)
            .order_by(PointGrant.created_at)
        )
        .scalars()
        .all()
    )
    active: list[PointGrant] = []
    expired: list[PointGrant] = []
    for grant in rows:
        if grant.expires_at is not None and _as_utc(grant.expires_at) <= now:
            expired.append(grant)
        else:
            active.append(grant)

    active.sort(key=_expire_sort_key)
    balance = sum(max(0, grant.remaining) for grant in active)

    for grant in expired:
        old = max(0, grant.remaining)
        if old <= 0:
            continue
        grant.remaining = 0
        db.add(
            PointTransaction(
                user_id=user_id,
                delta=-old,
                kind="expire",
                reason=f"到期作废：{grant.reason or grant.source}",
                balance_after=balance,
                ref=grant.id,
            )
        )
    if expired:
        db.flush()
    return active, balance


def _info(active: list[PointGrant], balance: int) -> PointInfo:
    expiries = [_as_utc(g.expires_at) for g in active if g.expires_at is not None]
    next_expire = min(expiries).isoformat() if expiries else None
    return PointInfo(
        balance=balance,
        daily_grant=settings.qa_points_daily_grant,
        expire_days=settings.qa_points_expire_days,
        points_per_cny=settings.qa_points_per_cny,
        daily_value_cny=round(settings.qa_points_daily_grant / settings.qa_points_per_cny, 2)
        if settings.qa_points_per_cny
        else 0.0,
        next_expire_at=next_expire,
    )


def ensure_daily_grant(db: Session, user_id: str) -> bool:
    """当天首次访问时发 150 积分；同一天只发一次。"""
    now = utcnow()
    active, balance = _settle(db, user_id, now)
    today = now.astimezone(CN_TZ).date()
    key = f"daily:{user_id}:{today.isoformat()}"
    existing = db.execute(select(PointGrant.id).where(PointGrant.grant_key == key)).scalar_one_or_none()
    if existing is not None:
        db.commit()
        return False

    amount = max(0, int(settings.qa_points_daily_grant))
    if amount <= 0:
        db.commit()
        return False

    grant = PointGrant(
        user_id=user_id,
        amount=amount,
        remaining=amount,
        source="daily",
        reason="每日赠送",
        grant_key=key,
        expires_at=now + timedelta(days=max(1, int(settings.qa_points_expire_days))),
    )
    db.add(grant)
    db.flush()
    new_balance = balance + amount
    db.add(
        PointTransaction(
            user_id=user_id,
            delta=amount,
            kind="daily_grant",
            reason=f"每日赠送（{today.isoformat()}）",
            balance_after=new_balance,
            ref=grant.id,
        )
    )
    db.commit()
    return True


def get_points_info(db: Session, user_id: str, *, grant_daily: bool = True) -> PointInfo:
    if grant_daily:
        ensure_daily_grant(db, user_id)
    active, balance = _settle(db, user_id)
    if not grant_daily:
        db.commit()
    return _info(active, balance)


def balance_snapshot(db: Session, user_id: str) -> int:
    """只读余额，不触发每日赠送、不写库，供后台列表批量展示。"""
    now = utcnow()
    rows = (
        db.execute(
            select(PointGrant).where(PointGrant.user_id == user_id, PointGrant.remaining > 0)
        )
        .scalars()
        .all()
    )
    return sum(
        max(0, g.remaining)
        for g in rows
        if g.expires_at is None or _as_utc(g.expires_at) > now
    )


def points_to_charge(cost_cny: float) -> int:
    """按当次估算成本换算应扣积分。"""
    if cost_cny <= 0 or settings.qa_points_per_cny <= 0:
        return 0
    raw = int(math.ceil(cost_cny * settings.qa_points_per_cny))
    return max(int(settings.qa_points_min_charge), raw)


def charge_qa(db: Session, user_id: str, cost_cny: float, *, ref: str | None = None) -> dict[str, int]:
    """问答扣分。余额不足时扣到 0 为止，不产生负余额。"""
    ensure_daily_grant(db, user_id)
    active, balance = _settle(db, user_id)
    due = points_to_charge(cost_cny)
    charged = min(due, balance)
    if charged <= 0:
        db.commit()
        return {"charged": 0, "required": due, "balance": balance}

    left = charged
    for grant in active:
        if left <= 0:
            break
        take = min(grant.remaining, left)
        grant.remaining -= take
        left -= take

    new_balance = balance - charged
    db.add(
        PointTransaction(
            user_id=user_id,
            delta=-charged,
            kind="qa_ask",
            reason=f"政策问答（估算成本 ¥{cost_cny:.4f}）",
            balance_after=new_balance,
            ref=ref,
        )
    )
    db.commit()
    return {"charged": charged, "required": due, "balance": new_balance}


def admin_adjust_points(
    db: Session,
    user_id: str,
    delta: int,
    reason: str,
    admin_id: str,
) -> int:
    """管理员加分/扣分。扣分不能把余额扣成负数。"""
    if delta == 0:
        raise ValueError("调整积分不能为 0")
    reason = (reason or "").strip()[:120] or "管理员调整"
    active, balance = _settle(db, user_id)

    if delta > 0:
        grant = PointGrant(
            user_id=user_id,
            amount=delta,
            remaining=delta,
            source="admin",
            reason=reason,
            created_by=admin_id,
            expires_at=None,
        )
        db.add(grant)
        db.flush()
        new_balance = balance + delta
        db.add(
            PointTransaction(
                user_id=user_id,
                delta=delta,
                kind="admin_add",
                reason=reason,
                balance_after=new_balance,
                ref=grant.id,
            )
        )
        db.commit()
        return new_balance

    need = -delta
    if need > balance:
        db.commit()
        raise ValueError(f"可扣积分不足：当前余额 {balance}")
    left = need
    for grant in active:
        if left <= 0:
            break
        take = min(grant.remaining, left)
        grant.remaining -= take
        left -= take
    new_balance = balance - need
    db.add(
        PointTransaction(
            user_id=user_id,
            delta=-need,
            kind="admin_deduct",
            reason=reason,
            balance_after=new_balance,
            ref=admin_id,
        )
    )
    db.commit()
    return new_balance


def points_overview(db: Session, user_id: str, *, grant_daily: bool = True) -> dict[str, Any]:
    if grant_daily:
        ensure_daily_grant(db, user_id)
    active, balance = _settle(db, user_id)
    if not grant_daily:
        db.commit()
    info = _info(active, balance)
    grants = (
        db.execute(
            select(PointGrant)
            .where(PointGrant.user_id == user_id)
            .order_by(PointGrant.created_at.desc())
            .limit(30)
        )
        .scalars()
        .all()
    )
    txs = (
        db.execute(
            select(PointTransaction)
            .where(PointTransaction.user_id == user_id)
            .order_by(PointTransaction.created_at.desc())
            .limit(30)
        )
        .scalars()
        .all()
    )
    return {
        "balance": info.balance,
        "daily_grant": info.daily_grant,
        "expire_days": info.expire_days,
        "points_per_cny": info.points_per_cny,
        "daily_value_cny": info.daily_value_cny,
        "next_expire_at": info.next_expire_at,
        "grants": [
            {
                "id": g.id,
                "amount": g.amount,
                "remaining": g.remaining,
                "source": g.source,
                "reason": g.reason,
                "created_at": _as_utc(g.created_at).isoformat(),
                "expires_at": _as_utc(g.expires_at).isoformat() if g.expires_at else None,
            }
            for g in grants
        ],
        "transactions": [
            {
                "id": tx.id,
                "delta": tx.delta,
                "kind": tx.kind,
                "reason": tx.reason,
                "balance_after": tx.balance_after,
                "ref": tx.ref,
                "created_at": _as_utc(tx.created_at).isoformat(),
            }
            for tx in txs
        ],
    }
