"""联合决策接口。

分三档，方便前端按需调用：
    /simulate —— 只跑路径对比（最轻）
    /full     —— 信用 + 退税 + 路径 + trace（默认，前端总览用这个）
    /explain  —— 在 full 之上让模型写解释（消耗 token，按需触发）
"""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException

from agents import tax_calc
from app.api.deps import Deps
from engine import decision_robust
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/decision", tags=["decision"])


@router.post("/simulate")
def simulate(
    profile: EnterpriseProfile,
    deps: Deps,
    as_of: date | None = None,
) -> dict[str, Any]:
    return deps.decision.simulate(profile, as_of=as_of).model_dump(mode="json")


@router.post("/robust")
def robust(
    profile: EnterpriseProfile,
    deps: Deps,
    as_of: date | None = None,
    capital_rate: float = 0.06,
    alpha: float = 0.05,
) -> dict[str, Any]:
    """有限候选分布鲁棒决策：期望 / CVaR / 最小最大后悔。"""
    return decision_robust.analyze(
        profile,
        as_of=as_of,
        capital_rate=capital_rate,
        alpha=alpha,
    )


@router.post("/full")
def full(profile: EnterpriseProfile, deps: Deps) -> dict[str, Any]:
    return tax_calc.run_deterministic(deps, profile)


@router.post("/explain")
def explain(profile: EnterpriseProfile, deps: Deps) -> dict[str, Any]:
    try:
        output = tax_calc.run_with_model(deps, profile)
        return output.model_dump(mode="json")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"模型调用失败：{exc}") from exc
