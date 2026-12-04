"""C 端个人税务引擎。

三个能力：
    deduction_check     七项专项附加扣除体检，找出漏填与漏掉的税
    pension_benefit     个人养老金抵税测算
    annual_settlement   综合所得年度汇算试算

全部确定性计算，规则来自 rules/individual_rules.json。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "individual_rules.json"
RULES = json.loads(_RULES_PATH.read_text(encoding="utf-8"))

BASIC = RULES["basic_deduction"]["annual"]
BRACKETS = RULES["tax_brackets"]
PENSION = RULES["pension"]
DEDUCTIONS = {d["code"]: d for d in RULES["special_deductions"]}


def tax_liability(taxable: float) -> tuple[float, float]:
    """按年度综合所得税率表算税额。返回 (税额, 适用边际税率)。"""
    taxable = max(0.0, taxable)
    prev = 0.0
    for bracket in BRACKETS:
        upper = bracket["upper"]
        if upper is None or taxable <= upper:
            rate = bracket["rate"]
            tax = taxable * rate - bracket["quick_deduction"]
            return max(0.0, round(tax, 2)), rate
        prev = upper
    last = BRACKETS[-1]
    return max(0.0, round(taxable * last["rate"] - last["quick_deduction"], 2)), last["rate"]


@dataclass
class DeductionItem:
    code: str
    name: str
    monthly: float
    annual: float
    basis: str
    declared: bool
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code, "name": self.name,
            "monthly": round(self.monthly, 2), "annual": round(self.annual, 2),
            "basis": self.basis, "declared": self.declared, "note": self.note,
        }


@dataclass
class DeductionCheck:
    items: list[DeductionItem] = field(default_factory=list)
    total_annual: float = 0.0
    declared_annual: float = 0.0
    missed_annual: float = 0.0
    missed_items: list[str] = field(default_factory=list)
    taxable_before: float = 0.0
    taxable_after: float = 0.0
    tax_before: float = 0.0
    tax_after: float = 0.0
    saved_tax: float = 0.0
    lost_tax: float = 0.0
    marginal_rate: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "items": [i.to_dict() for i in self.items],
            "total_annual": round(self.total_annual, 2),
            "declared_annual": round(self.declared_annual, 2),
            "missed_annual": round(self.missed_annual, 2),
            "missed_items": self.missed_items,
            "taxable_before": round(self.taxable_before, 2),
            "taxable_after": round(self.taxable_after, 2),
            "tax_before": round(self.tax_before, 2),
            "tax_after": round(self.tax_after, 2),
            "saved_tax": round(self.saved_tax, 2),
            "lost_tax": round(self.lost_tax, 2),
            "marginal_rate": self.marginal_rate,
            "policy_citations": [
                "《个人所得税专项附加扣除暂行办法》",
                "国务院关于提高个人所得税有关专项附加扣除标准的通知（2023）",
            ],
        }


def _compute_items(profile: dict[str, Any], declared_codes: set[str]) -> list[DeductionItem]:
    items: list[DeductionItem] = []

    children = int(profile.get("children_count", 0) or 0)
    if children > 0:
        rule = DEDUCTIONS["childcare"]
        items.append(DeductionItem(
            code="childcare", name=rule["name"], monthly=rule["monthly_per_unit"] * children,
            annual=rule["monthly_per_unit"] * children * 12, basis=f"{children} 个 3 岁以下子女",
            declared="childcare" in declared_codes, note=rule["note"],
        ))

    students = int(profile.get("student_count", 0) or 0)
    if students > 0:
        rule = DEDUCTIONS["education"]
        items.append(DeductionItem(
            code="education", name=rule["name"], monthly=rule["monthly_per_unit"] * students,
            annual=rule["monthly_per_unit"] * students * 12, basis=f"{students} 个子女在读",
            declared="education" in declared_codes, note=rule["note"],
        ))

    elderly = int(profile.get("elderly_count", 0) or 0)
    if elderly > 0:
        rule = DEDUCTIONS["elderly"]
        if profile.get("is_only_child"):
            monthly, basis = rule["monthly_only_child"], "独生子女，全额扣除"
        else:
            monthly, basis = rule["monthly_shared_cap"], "非独生子女，单人分摊上限"
        items.append(DeductionItem(
            code="elderly", name=rule["name"], monthly=monthly, annual=monthly * 12,
            basis=basis, declared="elderly" in declared_codes, note=rule["note"],
        ))

    edu = str(profile.get("education_level", "none"))
    if edu in ("degree", "certificate"):
        rule = DEDUCTIONS["continuing_edu"]
        monthly = rule["monthly_per_unit"] if edu == "degree" else 0.0
        annual = monthly * 12 if edu == "degree" else rule["annual_cap"]
        items.append(DeductionItem(
            code="continuing_edu", name=rule["name"], monthly=monthly, annual=annual,
            basis="学历继续教育" if edu == "degree" else "职业资格取证当年",
            declared="continuing_edu" in declared_codes, note=rule["note"],
        ))

    medical = float(profile.get("medical_self_paid", 0) or 0)
    if medical > DEDUCTIONS["medical"]["threshold"]:
        rule = DEDUCTIONS["medical"]
        annual = min(medical - rule["threshold"], rule["annual_cap"])
        items.append(DeductionItem(
            code="medical", name=rule["name"], monthly=0.0, annual=annual,
            basis=f"自付 {medical:,.0f} 元，超出 1.5 万部分", declared="medical" in declared_codes,
            note=rule["note"],
        ))

    has_loan = bool(profile.get("has_housing_loan"))
    # 关键：不能用「没有房贷」反推「一定在租房」。
    # 新用户什么都没填时，替他假设租房会凭空多出 1.8 万扣除额，
    # 属于把平台的假设当成用户的事实。必须由用户显式勾选。
    has_rent = bool(profile.get("has_housing_rent", False))
    tier = str(profile.get("city_tier", "tier1"))
    rent_rule = DEDUCTIONS["housing_rent"]
    rent_monthly = rent_rule["monthly_by_tier"].get(tier, 1500)

    if has_loan:
        rule = DEDUCTIONS["housing_loan"]
        items.append(DeductionItem(
            code="housing_loan", name=rule["name"], monthly=rule["monthly_per_unit"],
            annual=rule["monthly_per_unit"] * 12, basis="首套住房贷款", declared="housing_loan" in declared_codes,
            note=rule["note"] + "；与住房租金不可同时享受",
        ))
    elif has_rent:
        items.append(DeductionItem(
            code="housing_rent", name=rent_rule["name"], monthly=rent_monthly,
            annual=rent_monthly * 12, basis=f"{tier} 档租金标准",
            declared="housing_rent" in declared_codes, note=rent_rule["note"],
        ))
    # 两者都没勾：不列住房项，等用户自己声明

    return items


def deduction_check(profile: dict[str, Any], declared_codes: set[str] | None = None) -> DeductionCheck:
    """体检：应扣 vs 已扣，算出漏填导致的少省税额。"""
    declared = declared_codes or set()
    items = _compute_items(profile, declared)

    total = sum(i.annual for i in items)
    declared_total = sum(i.annual for i in items if i.declared)
    missed_total = total - declared_total

    income = float(profile.get("annual_income", 0) or 0)
    social = float(profile.get("social_insurance", 0) or 0)

    taxable_before = max(0.0, income - BASIC - social)
    taxable_after = max(0.0, taxable_before - total)

    tax_before, marginal = tax_liability(taxable_before)
    tax_after, _ = tax_liability(taxable_after)

    # 漏填损失：用"只有已申报扣除"的场景对比"全部申报"
    taxable_partial = max(0.0, taxable_before - declared_total)
    tax_partial, _ = tax_liability(taxable_partial)

    return DeductionCheck(
        items=items,
        total_annual=total,
        declared_annual=declared_total,
        missed_annual=missed_total,
        missed_items=[i.name for i in items if not i.declared and i.annual > 0],
        taxable_before=taxable_before,
        taxable_after=taxable_after,
        tax_before=tax_before,
        tax_after=tax_after,
        saved_tax=max(0.0, tax_before - tax_after),
        lost_tax=max(0.0, tax_partial - tax_after),
        marginal_rate=marginal,
    )


def pension_benefit(profile: dict[str, Any], declared_codes: set[str] | None = None) -> dict[str, Any]:
    """个人养老金抵税测算：存多少、省多少、退休领多少。"""
    check = deduction_check(profile, declared_codes)
    cap = PENSION["annual_cap"]
    deposit = min(max(0.0, float(profile.get("pension_deposit", 0) or 0)), cap)

    taxable_no_pension = check.taxable_after
    tax_now, _ = tax_liability(taxable_no_pension)
    tax_with, _ = tax_liability(max(0.0, taxable_no_pension - deposit))
    saved = max(0.0, tax_now - tax_with)

    # 领取端：本金按 3% 计税（简化，不含投资收益）
    withdraw_tax = deposit * PENSION["withdraw_rate"]
    net = saved - withdraw_tax

    max_scenario = max(0.0, tax_now - tax_liability(max(0.0, taxable_no_pension - cap))[0])

    return {
        "cap": cap,
        "deposit": round(deposit, 2),
        "saved_tax": round(saved, 2),
        "withdraw_tax": round(withdraw_tax, 2),
        "net_benefit": round(net, 2),
        "marginal_rate": check.marginal_rate,
        "if_max": {
            "deposit": cap,
            "saved_tax": round(max_scenario, 2),
            "net_benefit": round(max_scenario - cap * PENSION["withdraw_rate"], 2),
        },
        "note": "领取时按 3% 计税；未计投资收益，也未考虑时间价值。",
        "policy_citations": ["财政部 税务总局公告 2022 年第 34 号"],
    }


def annual_settlement(profile: dict[str, Any], declared_codes: set[str] | None = None,
                      prepaid_tax: float | None = None) -> dict[str, Any]:
    """年度汇算试算：应补 / 应退。"""
    check = deduction_check(profile, declared_codes)
    income = float(profile.get("annual_income", 0) or 0)
    payable = check.tax_after
    prepaid = float(prepaid_tax if prepaid_tax is not None else profile.get("prepaid_tax", 0) or 0)

    diff = payable - prepaid
    exempt = (abs(diff) <= 400) or (income <= 120000)

    return {
        "annual_income": round(income, 2),
        "taxable_income": round(check.taxable_after, 2),
        "payable": round(payable, 2),
        "prepaid": round(prepaid, 2),
        "balance": round(diff, 2),
        "result": "补税" if diff > 0 else ("退税" if diff < 0 else "持平"),
        "exempt": exempt,
        "exempt_reason": (
            "补税不超过 400 元" if 0 < diff <= 400
            else ("年收入不超过 12 万元" if income <= 120000 else "")
        ),
        "policy_citations": ["个人所得税综合所得汇算清缴管理办法"],
    }


def timeline() -> list[dict[str, Any]]:
    return RULES["timeline"]


# ---------------- 年终奖拆分 ----------------

BONUS = RULES["bonus_tax"]


def _bonus_bracket(monthly: float) -> dict:
    for b in BONUS["monthly_brackets"]:
        if b["upper"] is None or monthly <= b["upper"]:
            return b
    return BONUS["monthly_brackets"][-1]


def bonus_split(profile: dict, bonus: float, declared_codes: set[str] | None = None) -> dict:
    """年终奖：单独计税 vs 并入综合所得，哪个更省。"""
    bonus = max(0.0, float(bonus))
    if bonus <= 0:
        return {"bonus": 0, "note": "未填写年终奖"}

    check = deduction_check(profile, declared_codes)
    taxable_base = check.taxable_after

    # 方案一：单独计税（奖金 / 12 查月度表）
    bracket = _bonus_bracket(bonus / 12)
    tax_separate = max(0.0, bonus * bracket["rate"] - bracket["quick_deduction"])

    # 方案二：并入综合所得
    tax_all, _ = tax_liability(taxable_base + bonus)
    tax_without, _ = tax_liability(taxable_base)
    tax_merged = max(0.0, tax_all - tax_without)

    better = "separate" if tax_separate <= tax_merged else "merged"
    saving = abs(tax_separate - tax_merged)

    # 临界点提示：多发一元可能导致税负跳档
    near = []
    for cp in BONUS["critical_points"]:
        if 0 < cp - bonus <= 2000:
            b1 = _bonus_bracket(cp / 12)
            b2 = _bonus_bracket((cp + 1) / 12)
            loss = (cp + 1) * b2["rate"] - b2["quick_deduction"] - (cp * b1["rate"] - b1["quick_deduction"])
            near.append({"point": cp, "gap": round(cp - bonus, 2), "extra_tax": round(loss, 2)})

    return {
        "bonus": round(bonus, 2),
        "monthly_equivalent": round(bonus / 12, 2),
        "bracket_rate": bracket["rate"],
        "tax_separate": round(tax_separate, 2),
        "tax_merged": round(tax_merged, 2),
        "better": better,
        "better_label": "单独计税" if better == "separate" else "并入综合所得",
        "saving": round(saving, 2),
        "near_critical": near,
        "critical_points": BONUS["critical_points"],
        "note": BONUS["note"],
        "policy_citations": [BONUS["clause"]],
    }


def key_group_match(types: list[str]) -> dict:
    """重点群体创业扣减资格匹配。"""
    rule = RULES["key_group"]
    matched = [t for t in rule["types"] if t["code"] in set(types)]
    return {
        "eligible": bool(matched),
        "matched": matched,
        "annual_cap": rule["annual_cap"],
        "max_cap": round(rule["annual_cap"] * (1 + rule["max_uplift"]), 2),
        "note": rule["note"],
        "policy_citations": [rule["clause"]],
    }
