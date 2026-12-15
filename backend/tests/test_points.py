"""政策问答积分回归测试。

锁定：
1. 每日 150 积分需要手动领取，同一天只可领一次；
2. 150 积分按 ¥0.30 成本换算；
3. 扣分不产生负余额；
4. 管理员可加分/扣分，扣分不能超过余额；
5. 过期批次不再计入余额。
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core import points
from app.core.security import hash_password, utcnow
from app.core.usage import usage_tokens
from app.core.db import Base
from app.models.user import PointGrant, PointTransaction, User


@pytest.fixture()
def db(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'points.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with SessionLocal() as session:
        yield session


def _user(db) -> User:
    user = User(
        username="point_user",
        password_hash=hash_password("abc12345"),
        display_name="积分测试",
        email="points@example.com",
        email_verified_at=utcnow(),
    )
    db.add(user)
    db.flush()
    return user


def test_daily_claim_once_and_balance(db) -> None:
    user = _user(db)
    before = points.get_points_info(db, user.id)
    assert before.balance == 0
    assert before.can_claim_today is True

    claimed, first = points.claim_daily_points(db, user.id)
    again, second = points.claim_daily_points(db, user.id)
    assert claimed is True
    assert again is False
    assert first.balance == 150
    assert second.balance == 150
    assert first.can_claim_today is False
    assert first.daily_value_cny == 0.3

    rows = db.execute(select(PointGrant).where(PointGrant.user_id == user.id)).scalars().all()
    assert len(rows) == 1
    assert rows[0].source == "daily"
    assert rows[0].remaining == 150
    assert rows[0].expires_at is not None


def test_points_to_charge_matches_yuan_conversion(db) -> None:
    assert points.points_to_charge(0.3) == 150
    assert points.points_to_charge(0.006) == 3
    assert points.points_to_charge(0.0001) == 1
    assert points.points_to_charge(0) == 0


def test_usage_tokens_supports_new_and_old_fields() -> None:
    assert usage_tokens(SimpleNamespace(input_tokens=120, output_tokens=30)) == (120, 30)
    assert usage_tokens(SimpleNamespace(request_tokens=80, response_tokens=20)) == (80, 20)


def test_charge_qa_never_goes_negative(db) -> None:
    user = _user(db)
    points.claim_daily_points(db, user.id)
    result = points.charge_qa(db, user.id, 0.5)  # 需要 250 分，但只有 150
    assert result["charged"] == 150
    assert result["balance"] == 0
    assert points.get_points_info(db, user.id).balance == 0


def test_admin_adjust_add_and_deduct(db) -> None:
    user = _user(db)
    assert points.admin_adjust_points(db, user.id, 200, "活动奖励", "admin") == 200
    assert points.admin_adjust_points(db, user.id, -50, "人工扣减", "admin") == 150
    with pytest.raises(ValueError):
        points.admin_adjust_points(db, user.id, -999, "超额扣减", "admin")

    txs = db.execute(
        select(PointTransaction).where(PointTransaction.user_id == user.id).order_by(PointTransaction.created_at)
    ).scalars().all()
    kinds = [t.kind for t in txs]
    assert kinds == ["admin_add", "admin_deduct"]


def test_expired_grant_not_counted(db) -> None:
    user = _user(db)
    points.claim_daily_points(db, user.id)
    grant = db.execute(select(PointGrant).where(PointGrant.user_id == user.id)).scalar_one()
    grant.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()

    assert points.get_points_info(db, user.id).balance == 0
    db.refresh(grant)
    assert grant.remaining == 0
