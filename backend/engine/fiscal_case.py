"""Alternative 7/2025 scenario adapter for the QA workspace only.

Checks the configured expressions, then recomputes the reference from the
published bands in integer fen. No floating-point conversion for VAT.
"""

from decimal import ROUND_HALF_UP
from decimal import Decimal as D

from engine import credit
from engine.models import EnterpriseProfile


def money(n):
    return n.quantize(D(".01"), rounding=ROUND_HALF_UP)


def profile(v):
    return EnterpriseProfile(
        established_years=v["years"],
        start_score_tier=v["start"],
        prior_grade=None if v["prior"] == "无" else v["prior"],
        has_direct_d=v["direct"] == "是",
        can_account_accurately=v["accounts"] == "是",
        zero_declaration_months=v["months"],
        zero_declaration_reason=v.get("reason", "留抵"),
        deductions=[
            {"item_id": i["id"], "months" if i["unit"] == "月" else "times": v[i["id"]]}
            for i in credit.indicators()["items"]
            if v[i["id"]]
        ],
    )


def tier(v, rules):
    band = next(
        t for t in rules.raw["industry_tiers"] if v["industry"] in t["industries"]
    )
    return band, v["balance"] if band["id"] == "T1" else v["balance"] - v["base"]


def eligibility(v, rules, grade):
    band, amount = tier(v, rules)
    checks = rules.raw["eligibility"]
    threshold = next(x["threshold"] for x in checks if x["id"] == "E5")
    context = {
        "credit_grade": grade,
        "has_fraud_record": v["fraud"] == "是",
        "tax_penalty_times": v["penalties"],
        "enjoyed_immediate_refund": v["prefer"] == "是",
        "new_excess_credit": amount,
        "threshold": threshold,
    }
    reasons = [
        x["condition"]
        for x in checks
        if (x["id"] != "E5" or band["id"] != "T1")
        and not rules.expression("eligibility." + x["id"]).evaluate(context)
    ]
    if v["general"] != "是":
        reasons.append("一般纳税人条件")
    if band["id"] != "T1" and v["window"] != "是":
        reasons.append("连续期间及不重复使用条件")
    if amount <= 0:
        reasons.append("留抵基数应为正数")
    return reasons


def compute(v, rules):
    band, amount = tier(v, rules)
    split = D(band.get("threshold", amount))
    first = min(split, amount)
    r1 = D(str(band["ratio_new"]))
    r2 = D(str(band.get("ratio_excess", 0)))
    value = money((first * r1 + (amount - first) * r2) * v["ratio"] / 100)
    formula = f"{first:,.2f} × {r1:.0%}"
    if amount > first:
        formula += f" + {amount - first:,.2f} × {r2:.0%}"
    return value, f"（{formula}）× {v['ratio']}% = {value:,.2f} 元"


def reference(v):
    # Independent reference from article 7. Split before applying input ratio.
    fen = int(100 * v["balance"])
    if v["industry"] in {"其他", "房地产开发经营业"}:
        fen -= int(100 * v["base"])
        n = min(fen, 10**10) if v["industry"] == "其他" else fen
        weight = 60 * n + 30 * (fen - n)
    else:
        weight = 100 * fen
    return money(weight * v["ratio"] / 1000000)


def compare(v, rules, p, preview):
    grades = [
        v["grade"],
        credit.evaluate(p, extra_score=preview["restored_points"]).grade.value,
        credit.evaluate(p, extra_score=preview["restored_points"] + 1).grade.value,
    ]
    rows = []
    for i, label in enumerate(["按当前等级", "修复生效后", "再等一期且加 1 分"]):
        blocked = eligibility(v, rules, grades[i])
        amount = None if blocked else compute(v, rules)[0]
        cost = [D(0), v["cost"], v["cost"] + v["later"]][i]
        rows.append(
            {
                "name": label,
                "grade": grades[i],
                "blocked": blocked,
                "refund": amount,
                "cost": cost,
                "net": None if amount is None else amount - cost,
            }
        )
    return rows
