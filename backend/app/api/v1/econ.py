"""经济学曲线接口。

全部为确定性计算，不调用模型。每条曲线返回文献依据与不可外推的诚实标注。
文献来源见 papers/经济学机制融入平台方案.md。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import Deps
from engine import econ_curves

router = APIRouter(prefix="/econ", tags=["econ"])


class ComplianceIn(BaseModel):
    tax_rate: float = Field(default=0.13, ge=0.01, le=0.9)
    penalty: float = Field(default=1.5, ge=0.0, le=10.0)
    audit_effectiveness: float = Field(default=0.6, ge=0.05, le=1.0)
    audit_cost: float = Field(default=0.20, ge=0.01, le=5.0)
    accountability: float = Field(default=0.0, ge=0.0, le=5.0)
    beta: float = Field(default=0.5, ge=0.05, le=0.95)


class RefundPVIn(BaseModel):
    amount: float = Field(default=1_000_000, ge=0)
    age_years: float = Field(default=5.0, ge=0, le=100)
    loss_status: bool = False
    annual_rate: float = Field(default=0.06, ge=0, le=1)
    years: int = Field(default=5, ge=1, le=20)


class DragIn(BaseModel):
    income: float = Field(default=300_000, ge=0)
    growth: float = Field(default=0.05, ge=-0.5, le=1.0)


class FeeIn(BaseModel):
    score: float = Field(default=50.0, ge=0, le=100)
    base: float = Field(default=1_000_000, ge=0)
    lam: float = Field(default=0.001, ge=0, le=1)


@router.get("/laffer")
def laffer(
    deps: Deps,
    elasticity: float = 0.79,
    base: float = 1_000_000,
    current_tax_rate: float = 0.13,
) -> dict[str, Any]:
    """拉弗曲线与当前税率所处位置。"""
    return econ_curves.laffer_curve(elasticity, base, current_tax_rate)


@router.post("/compliance-cycle")
def compliance_cycle(payload: ComplianceIn, deps: Deps) -> dict[str, Any]:
    """稽查—遵从的复制者动态与内点基准。"""
    return econ_curves.compliance_cycle(**payload.model_dump())


@router.get("/adoption")
def adoption(
    deps: Deps,
    group: str = "medium",
    t0: float = 60.0,
    k: float = 0.045,
    horizon: int = 180,
) -> dict[str, Any]:
    """政策采纳 S 曲线，按群体分层。"""
    return econ_curves.adoption_curve(t0=t0, k=k, group=group, horizon=horizon)


@router.get("/salience")
def salience(deps: Deps, s: float = 0.6) -> dict[str, Any]:
    """显著度 → 知晓概率。"""
    return econ_curves.salience_probability(s)


@router.post("/refund-pv")
def refund_pv(payload: RefundPVIn, deps: Deps) -> dict[str, Any]:
    """税收优惠的已实现现值。"""
    return econ_curves.refund_present_value(**payload.model_dump())


@router.post("/fiscal-drag")
def fiscal_drag(payload: DragIn, deps: Deps) -> dict[str, Any]:
    """累进税率下的财政拖累。"""
    return econ_curves.fiscal_drag(payload.income, payload.growth)


@router.post("/complexity-fee")
def complexity_fee(payload: FeeIn, deps: Deps) -> dict[str, Any]:
    """复杂度费机制示意。"""
    return econ_curves.complexity_fee(payload.score, payload.base, payload.lam)
