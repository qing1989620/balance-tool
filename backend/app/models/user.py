"""用户域数据模型。

隔离原则：所有业务表都带 `user_id`，查询一律带过滤条件。
不依赖"记得加 where"——统一走 `repo` 层的函数，路由不允许直接写裸查询。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(160), nullable=False)
    display_name: Mapped[str] = mapped_column(String(40), default="")
    # 手机号可空：老账号与"用户名+密码"注册的用户没有手机号。
    # 唯一性靠唯一索引保证（SQLite 允许多个 NULL，正好满足"可空且唯一"）。
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    # 邮箱同样可空；email_verified_at 非空才代表"已验证"，可用于找回密码。
    email: Mapped[str | None] = mapped_column(String(254), nullable=True, unique=True, index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # 管理后台账号。普通注册永远为 False；管理接口额外校验，普通 token 进不了后台。
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PhoneCode(Base):
    """短信验证码。

    只存哈希，不存明文——数据库泄露时明文验证码等于可登录任意手机号。
    一次性消费：used_at 非空即视为已用，不做"同一码多次登录"。
    """

    __tablename__ = "phone_codes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(16), default="login")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    ip: Mapped[str] = mapped_column(String(45), default="")


class EmailCode(Base):
    """邮箱验证码。

    和 PhoneCode 一样只存哈希；purpose 区分注册/登录/绑定/重置。
    绑定邮箱的码额外带 user_id，防止 A 账号用 B 账号的码绑定。
    """

    __tablename__ = "email_codes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(254), index=True, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(12), default="login")
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    ip: Mapped[str] = mapped_column(String(45), default="")


class UserSession(Base):
    __tablename__ = "user_sessions"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class UserProfile(Base):
    """C 端个人档案。字段刻意保持少，只收计算必需项。"""

    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    annual_income: Mapped[float] = mapped_column(Float, default=0.0)       # 年综合所得
    social_insurance: Mapped[float] = mapped_column(Float, default=0.0)    # 三险一金个人缴纳
    city_tier: Mapped[str] = mapped_column(String(8), default="tier1")    # 房租扣除档
    has_housing_loan: Mapped[bool] = mapped_column(Boolean, default=False)
    has_housing_rent: Mapped[bool] = mapped_column(Boolean, default=False)  # 是否实际有住房租金支出
    children_count: Mapped[int] = mapped_column(Integer, default=0)       # 3 岁以下
    student_count: Mapped[int] = mapped_column(Integer, default=0)        # 3 岁至博士
    elderly_count: Mapped[int] = mapped_column(Integer, default=0)        # 60 岁以上
    is_only_child: Mapped[bool] = mapped_column(Boolean, default=False)
    education_level: Mapped[str] = mapped_column(String(16), default="none")  # 学历继续教育
    medical_self_paid: Mapped[float] = mapped_column(Float, default=0.0)  # 大病医疗自付
    pension_deposit: Mapped[float] = mapped_column(Float, default=0.0)    # 个人养老金缴存
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class HouseholdProfile(Base):
    """C 端家庭联合优化输入。

    payload 存 HouseholdInput 的 JSON；单独建表而不是塞进 UserProfile，
    因为家庭优化是双人结构，和单人档案不是同一张表。
    """

    __tablename__ = "household_profiles"

    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    payload: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class DeductionRecord(Base):
    """已申报的扣除项。用于对比"应扣"与"已扣"，找出漏填。"""

    __tablename__ = "deduction_records"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    item_code: Mapped[str] = mapped_column(String(24), nullable=False)
    monthly_amount: Mapped[float] = mapped_column(Float, default=0.0)
    months: Mapped[int] = mapped_column(Integer, default=12)
    declared: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    __table_args__ = (Index("ix_deduction_user_item", "user_id", "item_code", unique=True),)


class UserAction(Base):
    """政策动作日历：确认扣除、汇算、养老金缴存等有时点约束的动作。"""

    __tablename__ = "user_actions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action_code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(60), default="")
    due_date: Mapped[str] = mapped_column(String(10), default="")   # YYYY-MM-DD
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending|done|missed
    note: Mapped[str] = mapped_column(Text, default="")


class CalcSnapshot(Base):
    """测算快照：月度/年度报表的数据源。

    为什么单独存一份而不是实时重算：报表要回答"我这个月比上个月好在哪"，
    而档案是会被改写的——不存快照，历史就跟着一起变了，报表会自相矛盾。

    只存结论字段（等级、得分、可退税额、预计损失），明细放 payload；
    不存任何真实涉税凭证。
    """

    __tablename__ = "calc_snapshots"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    period: Mapped[str] = mapped_column(String(7), index=True, default="")   # YYYY-MM
    kind: Mapped[str] = mapped_column(String(10), default="enterprise")      # enterprise|individual
    grade: Mapped[str] = mapped_column(String(2), default="")
    final_score: Mapped[float] = mapped_column(Float, default=0.0)
    refundable: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_loss: Mapped[float] = mapped_column(Float, default=0.0)
    net_cash: Mapped[float] = mapped_column(Float, default=0.0)
    refund_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AuditLog(Base):
    """审计日志：登录、改档案、计算等关键动作。用于排查与合规。"""

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="")
    ip: Mapped[str] = mapped_column(String(45), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UsageLog(Base):
    """外部调用流水：LLM、邮件、短信等。管理后台看用量与成本。

    为什么单独建一张表：审计日志偏"合规动作"，而这里是"资源消耗"。
    LLM 的 tokens/成本、邮件和短信的调用次数，都需要长期保留做建模与复盘，
    不能和业务日志混在一起。
    """

    __tablename__ = "usage_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # llm_qa|llm_calc|email|sms
    provider: Mapped[str] = mapped_column(String(24), default="")
    model: Mapped[str] = mapped_column(String(48), default="")
    status: Mapped[str] = mapped_column(String(12), default="success")  # success|fail
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_cny: Mapped[float] = mapped_column(Float, default=0.0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    question: Mapped[str] = mapped_column(Text, default="")
    answer_summary: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str] = mapped_column(Text, default="")
    user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


class CaptchaCode(Base):
    """图形验证码。

    防的是两个点：
    - 自动化脚本绕过注册/发码接口；
    - 同一 IP 反复换邮箱刷号。

    只存哈希，不存明文；一次性消费，过期即失效。
    """

    __tablename__ = "captcha_codes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    ip: Mapped[str] = mapped_column(String(45), default="")


class PointGrant(Base):
    """积分发放批次。

    为什么要按批次存：每日赠送的 150 积分一周后过期，不能只记一个总余额，
    否则无法知道"哪 150 分先到期、用的时候先扣哪一批"。
    """

    __tablename__ = "point_grants"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(16), default="daily")  # daily|admin
    reason: Mapped[str] = mapped_column(String(120), default="")
    # 每日赠送用 daily:<user_id>:<YYYY-MM-DD> 去重；管理员发放可为空
    grant_key: Mapped[str | None] = mapped_column(String(80), nullable=True, unique=True, index=True)
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    __table_args__ = (Index("ix_point_grants_user_expiry", "user_id", "expires_at"),)


class PointTransaction(Base):
    """积分流水：每日赠送、问答扣减、管理员增减、到期作废。"""

    __tablename__ = "point_transactions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # daily_grant|qa_ask|admin_add|admin_deduct|expire
    reason: Mapped[str] = mapped_column(String(160), default="")
    balance_after: Mapped[int] = mapped_column(Integer, default=0)
    ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)

    __table_args__ = (Index("ix_point_tx_user_created", "user_id", "created_at"),)
