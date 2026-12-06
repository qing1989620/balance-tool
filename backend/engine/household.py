"""C 端家庭联合优化。

旧 C 端是一个个独立计算器：扣除体检、年终奖、养老金分别算。现实里这些选择
互相影响：专项附加扣除放给谁、房贷还是租金、年终奖单独还是并入、养老金存多少，
共同决定家庭总税负。

本模块把 1–2 位家庭成员放在一起，用精确枚举求“家庭总税负最小”：
- 子女照护/子女教育/赡养老人：可全部给一方，或双方各 50%；
- 住房贷款利息/住房租金：互斥，且只能由一方申报（不能 50/50）；
- 年终奖：单独计税 vs 并入综合所得，逐人比较；
- 个人养老金、继续教育、大病医疗：归各人自己，不跨人转移。

边界：
- 只算综合所得年度税率表，不含地方附加、经营所得、股权激励等；
- 不进行收入转移、不改变工资发放方式，只做扣除归属与计税方式选择；
- 养老金按 12,000 元/年上限；年终奖政策按现行延续期；
- 结论是“在给定收入与扣除下的最优归属”，不是税务筹划建议。
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from engine import individual
from engine.models import EnterpriseProfile  # noqa: F401  (保持与其它 engine 模块同风格)

BASIC = individual.BASIC
DEDUCTIONS = individual.DEDUCTIONS
PENSION = individual.PENSION
BONUS = individual.BONUS


class HouseholdMember(BaseModel):
    name: str = Field(default="成员", max_length=20)
    annual_income: float = Field(default=0, ge=0, le=100_000_000)
    social_insurance: float = Field(default=0, ge=0, le=10_000_000)
    has_housing_loan: bool = False
    has_housing_rent: bool = False
    education_level: Literal["none", "degree", "certificate"] = "none"
    medical_self_paid: float = Field(default=0, ge=0, le=10_000_000)
    pension_deposit: float = Field(default=0, ge=0, le=12_000)


class HouseholdInput(BaseModel):
    members: list[HouseholdMember] = Field(min_length=1, max_length=2)
    children_count: int = Field(default=0, ge=0, le=10)
    student_count: int = Field(default=0, ge=0, le=10)
    elderly_count: int = Field(default=0, ge=0, le=10)
    is_only_child: bool = False
    city_tier: Literal["tier1", "tier2", "tier3"] = "tier1"
    bonus: float = Field(default=0, ge=0, le=10_000_000)
    bonus_owner: int = Field(default=0, ge=0, le=1)

    @field_validator("bonus_owner")
    @classmethod
    def _owner_within_members(cls, value: int, info: Any) -> int:
        members = info.data.get("members") or []
        if members and value >= len(members):
            raise ValueError("bonus_owner 必须指向现有家庭成员")
        return value


@dataclass(frozen=True)
class SharedItem:
    key: str
    name: str
    annual: float
    splittable: bool
    note: str


@dataclass(frozen=True)
class HousingChoice:
    key: str
    name: str
    annual: float
    note: str


def _shared_items(payload: HouseholdInput) -> list[SharedItem]:
    items: list[SharedItem] = []
    if payload.children_count > 0:
        rule = DEDUCTIONS["childcare"]
        items.append(
            SharedItem(
                "childcare",
                rule["name"],
                rule["monthly_per_unit"] * payload.children_count * 12,
                True,
                f"{payload.children_count} 个 3 岁以下子女",
            )
        )
    if payload.student_count > 0:
        rule = DEDUCTIONS["education"]
        items.append(
            SharedItem(
                "education",
                rule["name"],
                rule["monthly_per_unit"] * payload.student_count * 12,
                True,
                f"{payload.student_count} 个子女在读",
            )
        )
    if payload.elderly_count > 0:
        rule = DEDUCTIONS["elderly"]
        monthly = rule["monthly_only_child"] if payload.is_only_child else rule["monthly_shared_cap"]
        items.append(
            SharedItem(
                "elderly",
                rule["name"],
                monthly * 12,
                True,
                "独生子女全额" if payload.is_only_child else "非独生子女单人分摊上限",
            )
        )
    return items


def _housing_options(payload: HouseholdInput) -> list[HousingChoice]:
    options: list[HousingChoice] = []
    if any(member.has_housing_loan for member in payload.members):
        options.append(HousingChoice("housing_loan", DEDUCTIONS["housing_loan"]["name"], 12_000, "首套住房贷款"))
    if any(member.has_housing_rent for member in payload.members):
        monthly = DEDUCTIONS["housing_rent"]["monthly_by_tier"].get(payload.city_tier, 1500)
        options.append(
            HousingChoice("housing_rent", DEDUCTIONS["housing_rent"]["name"], monthly * 12, f"{payload.city_tier} 档租金")
        )
    return options


def _own_deductions(member: HouseholdMember) -> dict[str, float]:
    own: dict[str, float] = {}
    if member.education_level == "degree":
        own["continuing_edu"] = DEDUCTIONS["continuing_edu"]["monthly_per_unit"] * 12
    elif member.education_level == "certificate":
        own["continuing_edu"] = DEDUCTIONS["continuing_edu"]["annual_cap"]
    if member.medical_self_paid > DEDUCTIONS["medical"]["threshold"]:
        own["medical"] = min(
            member.medical_self_paid - DEDUCTIONS["medical"]["threshold"],
            DEDUCTIONS["medical"]["annual_cap"],
        )
    if member.pension_deposit > 0:
        own["pension"] = min(member.pension_deposit, PENSION["annual_cap"])
    return own


def _bonus_tax(bonus: float) -> float:
    if bonus <= 0:
        return 0.0
    monthly = bonus / 12
    for bracket in BONUS["monthly_brackets"]:
        upper = bracket["upper"]
        if upper is None or monthly <= upper:
            return max(0.0, bonus * bracket["rate"] - bracket["quick_deduction"])
    return 0.0


def _member_tax(
    member: HouseholdMember,
    shared: float,
    bonus: float,
    bonus_mode: Literal["merged", "separate"],
) -> dict[str, float]:
    own = _own_deductions(member)
    pension = own.get("pension", 0.0)
    other_own = sum(value for key, value in own.items() if key != "pension")
    taxable = max(0.0, member.annual_income - BASIC - member.social_insurance - other_own - shared - pension)
    base_tax, _ = individual.tax_liability(taxable)

    if bonus <= 0:
        total_tax = base_tax
        bonus_tax = 0.0
        taxable_with_bonus = taxable
    elif bonus_mode == "separate":
        bonus_tax = _bonus_tax(bonus)
        total_tax = base_tax + bonus_tax
        taxable_with_bonus = taxable
    else:
        bonus_tax = 0.0
        total_tax = individual.tax_liability(taxable + bonus)[0]
        taxable_with_bonus = taxable + bonus

    return {
        "taxable": round(taxable_with_bonus, 2),
        "tax": round(total_tax, 2),
        "base_tax": round(base_tax, 2),
        "bonus_tax": round(bonus_tax, 2),
        "pension": round(pension, 2),
        "own_deductions": round(other_own, 2),
    }


def _allocation_options(item: SharedItem, member_count: int) -> list[float]:
    """返回“给第一人的比例”；1=全给第一人，0=全给第二人，0.5=平分。"""
    if member_count == 1:
        return [1.0]
    if item.splittable:
        return [1.0, 0.5, 0.0]
    return [1.0, 0.0]


def _evaluate(
    payload: HouseholdInput,
    shared_items: list[SharedItem],
    housing: HousingChoice | None,
    shares: list[float],
    bonus_mode: Literal["merged", "separate"],
) -> dict[str, Any]:
    members = payload.members
    shared_by_member = [0.0 for _ in members]
    allocation_rows: list[dict[str, Any]] = []

    for item, share in zip(shared_items, shares):
        if len(members) == 1:
            shared_by_member[0] += item.annual
            allocation_rows.append(
                {"key": item.key, "name": item.name, "annual": round(item.annual, 2), "to": members[0].name, "share": 1.0}
            )
        else:
            shared_by_member[0] += item.annual * share
            shared_by_member[1] += item.annual * (1.0 - share)
            if share == 0.5:
                to = "双方各 50%"
            elif share == 1.0:
                to = members[0].name
            else:
                to = members[1].name
            allocation_rows.append(
                {"key": item.key, "name": item.name, "annual": round(item.annual, 2), "to": to, "share": share}
            )

    if housing is not None:
        # 住房只能由一方申报，不能 50/50；这里 shares 的最后一个值只取 0 或 1。
        housing_share = shares[len(shared_items)] if len(members) > 1 else 1.0
        target = 0 if housing_share == 1.0 else 1
        shared_by_member[target] += housing.annual
        allocation_rows.append(
            {
                "key": housing.key,
                "name": housing.name,
                "annual": round(housing.annual, 2),
                "to": members[target].name,
                "share": 1.0,
            }
        )

    owner = min(payload.bonus_owner, len(members) - 1)
    member_rows = []
    total_tax = 0.0
    for index, member in enumerate(members):
        bonus = payload.bonus if index == owner else 0.0
        row = _member_tax(member, shared_by_member[index], bonus, bonus_mode)
        member_rows.append(
            {
                "name": member.name,
                "annual_income": round(member.annual_income, 2),
                "shared_deduction": round(shared_by_member[index], 2),
                **row,
            }
        )
        total_tax += row["tax"]

    return {
        "members": member_rows,
        "total_tax": round(total_tax, 2),
        "allocation": allocation_rows,
        "housing": housing.key if housing else None,
        "bonus_mode": bonus_mode if payload.bonus > 0 else "none",
    }


def optimize(payload: HouseholdInput) -> dict[str, Any]:
    """枚举共享扣除归属与住房选择，返回家庭总税负最小的方案。"""
    shared = _shared_items(payload)
    housing_options = _housing_options(payload) or [None]
    members = payload.members
    options = [_allocation_options(item, len(members)) for item in shared]
    housing_options_shares = [[1.0, 0.0] if len(members) > 1 else [1.0] for _ in housing_options]

    best: dict[str, Any] | None = None
    for housing, housing_shares in zip(housing_options, housing_options_shares):
        for shares in product(*options, *([housing_shares] if housing else [])):
            shared_shares = list(shares[: len(shared)])
            for bonus_mode in (("merged", "separate") if payload.bonus > 0 else ("none",)):
                candidate = _evaluate(
                    payload,
                    shared,
                    housing,
                    shared_shares + (list(shares[len(shared):]) if housing else []),
                    bonus_mode,  # type: ignore[arg-type]
                )
                if best is None or candidate["total_tax"] < best["total_tax"]:
                    best = candidate

    if best is None:
        best = _evaluate(payload, shared, None, [1.0] * len(shared), "none")

    # 基线：所有共享扣除给第一人，住房取第一个可用项，年终奖并入。
    baseline = _evaluate(
        payload,
        shared,
        housing_options[0],
        [1.0] * len(shared) + ([1.0] if housing_options[0] else []),
        "merged" if payload.bonus > 0 else "none",  # type: ignore[arg-type]
    )

    return {
        "optimized": best,
        "baseline": baseline,
        "savings": round(baseline["total_tax"] - best["total_tax"], 2),
        "inputs": {
            "members": len(members),
            "children": payload.children_count,
            "students": payload.student_count,
            "elderly": payload.elderly_count,
            "bonus": payload.bonus,
        },
        "notes": [
            "共享扣除只能申报一次；子女/教育/赡养可双方各 50%，住房只能由一方申报。",
            "年终奖逐人比较单独计税与并入综合所得；养老金、继续教育、大病医疗归各人自己。",
            "只算综合所得年度税率表，不含地方附加、经营所得与股权激励。",
            "结论是给定收入与扣除下的最优归属，不构成税务筹划建议。",
        ],
        "policy_citations": [
            "《个人所得税专项附加扣除暂行办法》",
            "财政部 税务总局公告 2023 年第 30 号（全年一次性奖金）",
            "财政部 税务总局公告 2022 年第 34 号（个人养老金）",
        ],
    }
