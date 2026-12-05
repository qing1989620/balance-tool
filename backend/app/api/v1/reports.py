"""月度 / 年度报表。

数据源是 calc_snapshots（测算快照）：每次"保存本次测算"写一行结论。
不实时重算历史——档案会被改写，重算会让上个月的报表跟着变。

口径：同一期间保存多次时，报表取**最后一条**（视为最新结论），
同时在响应里给出该期间的保存次数，避免"看到 3 条就以为算错了"。
"""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser
from app.core.db import get_db
from app.models.user import CalcSnapshot
from engine import credit as credit_engine
from engine import credit_impact
from engine import refund as refund_engine
from engine import cashflow
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/reports", tags=["reports"])


def _period_of(when: date | None = None) -> str:
    d = when or date.today()
    return f"{d.year:04d}-{d.month:02d}"


@router.post("/snapshots")
def save_snapshot(
    profile: EnterpriseProfile,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """保存本次测算结论。服务端重跑引擎，不信任前端传来的数字。"""
    credit = credit_engine.evaluate(profile)
    refund = refund_engine.evaluate(profile, credit.grade)
    impact = credit_impact.analyze(profile)
    decision = cashflow.simulate(profile)

    best = next(
        (p for p in decision.paths if p.id == decision.recommended_path_id),
        None,
    )

    row = CalcSnapshot(
        user_id=user.id,
        period=_period_of(),
        kind="enterprise",
        grade=credit.grade.value,
        final_score=credit.final_score,
        refundable=refund.refundable_amount,
        estimated_loss=float(impact["total_estimated_loss"]),
        net_cash=float(best.net_cash if best else 0.0),
        refund_eligible=refund.eligible,
        payload=json.dumps(
            {
                "deductions": [d.item_id for d in credit.deduction_details],
                "industry": profile.industry.value,
                "recommended_path": decision.recommended_path_id,
                "blocked_reasons": refund.blocked_reasons,
            },
            ensure_ascii=False,
        ),
    )
    db.add(row)
    db.commit()

    return {
        "id": row.id,
        "period": row.period,
        "grade": row.grade,
        "final_score": row.final_score,
        "refundable": row.refundable,
        "estimated_loss": row.estimated_loss,
        "net_cash": row.net_cash,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "note": "已保存快照；同一期间多次保存时报表取最后一条",
    }


@router.get("/snapshots")
def list_snapshots(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    year: int | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    stmt = select(CalcSnapshot).where(CalcSnapshot.user_id == user.id)
    if year:
        stmt = stmt.where(CalcSnapshot.period.like(f"{year:04d}-%"))
    rows = db.execute(stmt.order_by(CalcSnapshot.created_at.desc()).limit(min(limit, 500))).scalars().all()
    return [
        {
            "id": r.id,
            "period": r.period,
            "grade": r.grade,
            "final_score": r.final_score,
            "refundable": r.refundable,
            "estimated_loss": r.estimated_loss,
            "net_cash": r.net_cash,
            "refund_eligible": r.refund_eligible,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.delete("/snapshots/{snapshot_id}")
def delete_snapshot(
    snapshot_id: str,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    row = db.get(CalcSnapshot, snapshot_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=404, detail="没有找到这条记录")
    db.delete(row)
    db.commit()
    return {"status": "deleted"}


def _aggregate(rows: list[CalcSnapshot], year: int) -> dict[str, Any]:
    """把快照按月聚合：每月取最后一条作为该月结论。"""
    by_month: dict[str, CalcSnapshot] = {}
    counts: dict[str, int] = {}
    for r in sorted(rows, key=lambda x: x.created_at or date.min):
        by_month[r.period] = r
        counts[r.period] = counts.get(r.period, 0) + 1

    months: list[dict[str, Any]] = []
    for m in range(1, 13):
        key = f"{year:04d}-{m:02d}"
        row = by_month.get(key)
        months.append(
            {
                "period": key,
                "saved": bool(row),
                "saves": counts.get(key, 0),
                "grade": row.grade if row else "",
                "final_score": row.final_score if row else None,
                "refundable": row.refundable if row else None,
                "estimated_loss": row.estimated_loss if row else None,
                "net_cash": row.net_cash if row else None,
                "refund_eligible": row.refund_eligible if row else None,
            }
        )

    saved = [m for m in months if m["saved"]]
    latest = saved[-1] if saved else None
    prev = saved[-2] if len(saved) >= 2 else None

    return {
        "year": year,
        "months": months,
        "saved_months": len(saved),
        "latest": latest,
        "score_change": (
            round((latest["final_score"] or 0) - (prev["final_score"] or 0), 1)
            if latest and prev
            else None
        ),
        "refund_change": (
            round((latest["refundable"] or 0) - (prev["refundable"] or 0), 2)
            if latest and prev
            else None
        ),
        "total_refundable_latest": latest["refundable"] if latest else 0,
        "total_estimated_loss_latest": latest["estimated_loss"] if latest else 0,
        "note": "同一期间多次保存时取最后一条；未保存的月份留空，不用插值补齐。",
    }


@router.get("/monthly")
def monthly(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    year: int | None = None,
) -> dict[str, Any]:
    y = year or date.today().year
    rows = (
        db.execute(
            select(CalcSnapshot).where(
                CalcSnapshot.user_id == user.id, CalcSnapshot.period.like(f"{y:04d}-%")
            )
        )
        .scalars()
        .all()
    )
    return _aggregate(rows, y)


@router.get("/annual")
def annual(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    year: int | None = None,
) -> dict[str, Any]:
    y = year or date.today().year
    data = monthly(user, db, y)
    months = data["months"]
    saved = [m for m in months if m["saved"]]

    best = max(saved, key=lambda m: m["final_score"] or 0) if saved else None
    worst = min(saved, key=lambda m: m["final_score"] or 0) if saved else None
    eligible_months = [m for m in saved if m["refund_eligible"]]

    return {
        **data,
        "summary": {
            "saved_months": len(saved),
            "best_month": best,
            "worst_month": worst,
            "eligible_months": len(eligible_months),
            "avg_score": round(sum(m["final_score"] or 0 for m in saved) / len(saved), 1) if saved else None,
            "max_refundable": max((m["refundable"] or 0) for m in saved) if saved else 0,
        },
        "note": "年度汇总只统计已保存快照的月份；没有快照的月份不计入平均。",
    }
