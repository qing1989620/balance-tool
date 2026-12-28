"""C 端个人工作台接口。

隔离：所有接口都依赖 CurrentUser，查询强制带 user_id。
可观测：每次计算打一个 trace span，便于排查"为什么算这个数"。
"""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser
from app.core.db import get_db
from app.models.user import DeductionRecord, HouseholdProfile, UserAction, UserProfile
from engine import household, individual
from runtime.trace import Trace

router = APIRouter(prefix="/me", tags=["me"])


class ProfileIn(BaseModel):
    annual_income: float = Field(default=0, ge=0, le=100_000_000)
    social_insurance: float = Field(default=0, ge=0, le=10_000_000)
    city_tier: str = Field(default="tier1", pattern="^(tier1|tier2|tier3)$")
    has_housing_loan: bool = False
    has_housing_rent: bool = False
    children_count: int = Field(default=0, ge=0, le=10)
    student_count: int = Field(default=0, ge=0, le=10)
    elderly_count: int = Field(default=0, ge=0, le=10)
    is_only_child: bool = False
    education_level: str = Field(default="none", pattern="^(none|degree|certificate)$")
    medical_self_paid: float = Field(default=0, ge=0, le=10_000_000)
    pension_deposit: float = Field(default=0, ge=0, le=12000)


class DeclarationsIn(BaseModel):
    codes: list[str] = Field(default_factory=list, description="已申报的扣除项 code 列表")


class SettlementIn(BaseModel):
    prepaid_tax: float = Field(default=0, ge=0)


class BonusIn(BaseModel):
    bonus: float = Field(ge=0, le=10_000_000)


class KeyGroupIn(BaseModel):
    types: list[str] = Field(default_factory=list)


def _get_or_create_profile(db: Session, user_id: str) -> UserProfile:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        # 首次打开工作台时，档案、扣除和养老金接口可能同时建档。
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = db.get(UserProfile, user_id)
            if existing is None:
                raise
            return existing
        db.refresh(profile)
    return profile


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
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def _declared_codes(db: Session, user_id: str) -> set[str]:
    rows = db.execute(
        select(DeductionRecord.item_code).where(
            DeductionRecord.user_id == user_id, DeductionRecord.declared.is_(True)
        )
    ).scalars().all()
    return set(rows)


@router.get("/profile")
def get_profile(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    return _profile_dict(_get_or_create_profile(db, user.id))


@router.put("/profile")
def put_profile(payload: ProfileIn, user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    profile = _get_or_create_profile(db, user.id)
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return _profile_dict(profile)


@router.get("/declarations")
def get_declarations(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    rows = db.execute(
        select(DeductionRecord).where(DeductionRecord.user_id == user.id)
    ).scalars().all()
    return {
        "codes": [r.item_code for r in rows if r.declared],
        "records": [
            {"code": r.item_code, "monthly": r.monthly_amount, "months": r.months, "declared": r.declared}
            for r in rows
        ],
    }


@router.put("/declarations")
def put_declarations(
    payload: DeclarationsIn, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    # 用"全量覆盖"语义，避免增量更新的状态不一致
    db.execute(delete(DeductionRecord).where(DeductionRecord.user_id == user.id))
    for code in dict.fromkeys(payload.codes):
        db.add(DeductionRecord(user_id=user.id, item_code=code, declared=True))
    db.commit()
    return {"codes": list(dict.fromkeys(payload.codes))}


@router.get("/deduction-check")
def deduction_check(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    profile = _get_or_create_profile(db, user.id)
    trace = Trace(tenant_id=user.id)

    with trace.span("engine.individual.deduction", "engine", user=user.username):
        result = individual.deduction_check(_profile_dict(profile), _declared_codes(db, user.id))

    payload = result.to_dict()
    payload["trace"] = trace.to_dict()
    return payload


@router.get("/pension")
def pension(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    profile = _get_or_create_profile(db, user.id)
    return individual.pension_benefit(_profile_dict(profile), _declared_codes(db, user.id))


@router.post("/settlement")
def settlement(
    payload: SettlementIn, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    profile = _get_or_create_profile(db, user.id)
    return individual.annual_settlement(
        _profile_dict(profile), _declared_codes(db, user.id), payload.prepaid_tax
    )


@router.get("/timeline")
def timeline(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> list[dict[str, Any]]:
    """政策动作日历。根据当前日期标出"临近 / 已过"。"""
    today = date.today()
    out = []
    for item in individual.timeline():
        window = item["window"]
        start_md, end_md = window.split(" 至 ")
        year = today.year
        start = date.fromisoformat(f"{year}-{start_md}")
        end = date.fromisoformat(f"{year}-{end_md}")
        if today > end:
            start = date.fromisoformat(f"{year + 1}-{start_md}")
            end = date.fromisoformat(f"{year + 1}-{end_md}")
        days_left = (end - today).days
        out.append({
            **item,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "days_left": days_left,
            "status": "open" if start <= today <= end else ("upcoming" if today < start else "closed"),
        })
    return out


@router.get("/actions")
def list_actions(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> list[dict[str, Any]]:
    rows = db.execute(
        select(UserAction).where(UserAction.user_id == user.id).order_by(UserAction.due_date)
    ).scalars().all()
    return [
        {"code": r.action_code, "title": r.title, "due_date": r.due_date, "status": r.status, "note": r.note}
        for r in rows
    ]


@router.post("/bonus")
def bonus(
    payload: BonusIn, user: CurrentUser, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    profile = _get_or_create_profile(db, user.id)
    return individual.bonus_split(_profile_dict(profile), payload.bonus, _declared_codes(db, user.id))


@router.post("/key-group")
def key_group(payload: KeyGroupIn) -> dict[str, Any]:
    return individual.key_group_match(payload.types)


def _household_response(row: HouseholdProfile | None) -> dict[str, Any]:
    if row is None:
        return {"saved": False, "payload": None, "updated_at": None}
    try:
        payload = json.loads(row.payload or "{}")
    except json.JSONDecodeError:
        payload = None
    return {
        "saved": payload is not None,
        "payload": payload,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/household")
def get_household(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """读取已保存的家庭优化输入。"""
    return _household_response(db.get(HouseholdProfile, user.id))


@router.put("/household")
def put_household(
    payload: household.HouseholdInput,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """保存家庭优化输入到账号（按 user_id 隔离）。"""
    row = db.get(HouseholdProfile, user.id)
    if row is None:
        row = HouseholdProfile(user_id=user.id)
        db.add(row)
    row.payload = payload.model_dump_json()
    db.commit()
    db.refresh(row)
    return _household_response(row)


@router.post("/household/optimize")
def household_optimize(
    payload: household.HouseholdInput,
    user: CurrentUser,
) -> dict[str, Any]:
    """家庭联合优化：扣除归属、房贷/租金、年终奖、养老金合并求最小总税负。"""
    return household.optimize(payload)
