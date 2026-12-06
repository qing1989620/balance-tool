"""B 端用工与治理接口。"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import Deps
from engine import employer

router = APIRouter(prefix="/employer", tags=["employer"])


class FundIn(BaseModel):
    employees: int = Field(ge=0, le=100000)
    avg_wage: float = Field(ge=0, le=10_000_000)
    disabled_count: int = Field(default=0, ge=0, le=100000)
    required_ratio: float = Field(default=0.015, ge=0, le=0.1)


class CapitalIn(BaseModel):
    registered_capital: float = Field(ge=0)
    paid_in: float = Field(default=0, ge=0)
    established_year: int | None = None
    established_on: date | None = None


@router.post("/disability-fund")
def fund(payload: FundIn, deps: Deps) -> dict[str, Any]:
    return employer.disability_fund(
        payload.employees, payload.avg_wage, payload.disabled_count, payload.required_ratio
    )


@router.post("/capital-deadline")
def capital(payload: CapitalIn, deps: Deps) -> dict[str, Any]:
    return employer.capital_deadline(
        payload.registered_capital,
        payload.paid_in,
        established_year=payload.established_year,
        established_on=payload.established_on,
    )
