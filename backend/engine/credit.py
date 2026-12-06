"""信用评分推演器。

纯函数式规则计算：不访问网络、不调用大模型、不读写数据库。
输入 EnterpriseProfile，输出 CreditResult，结果可逐项复算。
"""

from __future__ import annotations

from engine.models import (
    CreditGrade,
    CreditResult,
    DeductionDetail,
    EnterpriseProfile,
)
from engine.rules import load_rule_set

_RULE_SET = load_rule_set("credit")
_RULES = _RULE_SET.raw

_START_SCORES = {item["id"]: item for item in _RULES["start_scores"]}
_DEDUCTIONS = {item["id"]: item for item in _RULES["deduction_items"]}

GRADE_ORDER = {CreditGrade.A: 5, CreditGrade.B: 4, CreditGrade.M: 3, CreditGrade.C: 2, CreditGrade.D: 1}


def _resolve_grade(score: float, profile: EnterpriseProfile, blocks_a: list[str]) -> CreditGrade:
    if profile.has_direct_d:
        return CreditGrade.D
    if score < 40:
        return CreditGrade.D
    if score < 70:
        return CreditGrade.C
    if score < 90:
        return CreditGrade.B
    # >= 90
    if blocks_a:
        return CreditGrade.B
    return CreditGrade.A


def _collect_blocks(profile: EnterpriseProfile) -> list[str]:
    """从规则库的 no_a_conditions 表达式求值，不再在 Python 里写 if。

    表达式变量与字段一一对应；新增/修改不得评 A 的情形只改 JSON。
    """
    context = {
        "established_years": profile.established_years,
        "prior_grade": profile.prior_grade.value if profile.prior_grade else None,
        "zero_declaration_months": profile.zero_declaration_months,
        "zero_declaration_reason": profile.zero_declaration_reason,
        "can_account_accurately": profile.can_account_accurately,
    }
    blocks: list[str] = []
    for rule in _RULES.get("no_a_conditions", []):
        rule_id = rule.get("id")
        if not rule_id:
            continue
        compiled = _RULE_SET.expressions.get(f"no_a_conditions.{rule_id}")
        if compiled is None:
            continue
        if bool(compiled.evaluate(context)):
            blocks.append(rule.get("name", rule_id))
    return blocks


def evaluate(profile: EnterpriseProfile, extra_score: float = 0.0) -> CreditResult:
    """推演信用得分与等级。

    extra_score 用于注入"整体守信修复"等加分，默认 0，保持向后兼容。
    """
    start = _START_SCORES[profile.start_score_tier]["score"]

    details: list[DeductionDetail] = []
    total = 0.0
    for d in profile.deductions:
        rule = _DEDUCTIONS.get(d.item_id)
        if rule is None:
            continue
        if rule["unit"] == "月":
            points = rule["deduct"] * d.months
        else:
            points = rule["deduct"] * d.times
        if points <= 0:
            continue
        total += points
        details.append(
            DeductionDetail(
                item_id=rule["id"],
                name=rule["name"],
                deduct=rule["deduct"],
                months=d.months,
                times=d.times,
                points=round(points, 2),
                clause=rule["clause"],
            )
        )

    raw = start - total
    final = max(0.0, min(100.0, raw + extra_score))
    notes: list[str] = []

    # 社保欠缴同时影响开票额度与退税资格，这里显式提示耦合
    if any(d.item_id == "D03" for d in profile.deductions):
        notes.append("存在社保欠缴扣分：除影响信用等级外，还将连带影响发票额度、留抵退税资格与银税互动贷款。")

    blocks = _collect_blocks(profile)
    if blocks:
        notes.append("存在不能评为A级的情形：" + "；".join(blocks))

    grade = _resolve_grade(final, profile, blocks)

    # M级：新设或评价年度内无生产经营业务收入且得分70以上
    if (
        grade in (CreditGrade.A, CreditGrade.B)
        and profile.established_years < 3
        and final >= 70
    ):
        grade = CreditGrade.M

    citations = [
        "国家税务总局公告2025年第12号《纳税缴费信用管理办法》",
        "评价指标：起评分三档、扣分按月计算",
        "第十八条：不得评为A级的四种情形",
    ]

    return CreditResult(
        start_score=start,
        total_deduction=round(total, 2),
        raw_score=round(raw, 2),
        final_score=round(final, 2),
        grade=grade,
        deduction_details=details,
        blocks_a=blocks,
        notes=notes,
        policy_citations=citations,
    )


def _ratio_tiers() -> list[dict]:
    """从规则库取"带修复比例"的档位，按比例从高到低排。

    比例只在 credit_rules.json 里定义一处。引擎里再抄一份必然与规则库漂移——
    上一版就是硬编码 100/80/60，而规则库有 100/80/60/40 四档。
    """
    rules = _RULES.get("repair_rules", [])
    tiers = [r for r in rules if r.get("restore_ratio") is not None]
    return sorted(tiers, key=lambda r: float(r["restore_ratio"]), reverse=True)


def _pick_tier(tiers: list[dict], days_elapsed: int) -> dict:
    """按已过天数选当前适用档位。

    先看有明确天数上限的档位（3 日 / 30 日），取第一个"还没超期"的；
    都超期了，就落到无天数上限、且标了 auto_apply 的那一档。
    auto_apply=false 的档（40% 档，条件表述与第一档相同）不自动套用。
    """
    dated = [t for t in tiers if t.get("max_days") is not None and t.get("auto_apply", True)]
    for tier in sorted(dated, key=lambda t: int(t["max_days"])):
        if days_elapsed <= int(tier["max_days"]):
            return tier

    for tier in tiers:
        if tier.get("max_days") is None and tier.get("auto_apply", True):
            return tier
    return tiers[-1]


def repair_preview(profile: EnterpriseProfile, item_ids: list[str], days_elapsed: int = 3) -> dict:
    """模拟修复指定扣分项后的得分变化。

    档位与比例全部来自 credit_rules.json 的 repair_rules：
    3 日内 100%、30 日内 80%、超 30 日 60%；40% 档并存但需认定，不自动套用。
    响应同时给出全部档位的测算结果，让"最保守能到哪"一眼可见。
    """
    tiers = _ratio_tiers()
    applied = _pick_tier(tiers, days_elapsed)

    base = evaluate(profile)
    affected = [d for d in base.deduction_details if d.item_id in item_ids]
    base_points = sum(d.points for d in affected)

    def _score_with(ratio: float) -> tuple[float, float]:
        restored = base_points * ratio
        # 必须从 raw_score 加回，不能从 final_score 加回：
        # 当扣分超过起评分时 final_score 已被截到 0，从 0 往上加会把
        # “被截掉的那部分负分”当成可恢复空间，导致修复效果被高估。
        return max(0.0, min(100.0, base.raw_score + restored)), restored

    after_score, restored = _score_with(float(applied["restore_ratio"]))

    detail_tiers = []
    for tier in tiers:
        score, points = _score_with(float(tier["restore_ratio"]))
        detail_tiers.append(
            {
                "id": tier.get("id", ""),
                "name": tier.get("name", ""),
                "condition": tier.get("condition", ""),
                "ratio": float(tier["restore_ratio"]),
                "restored_points": round(points, 2),
                "after_score": round(score, 2),
                "auto_apply": bool(tier.get("auto_apply", True)),
                "applicable": tier.get("id") == applied.get("id"),
                "note": tier.get("note", ""),
            }
        )

    return {
        "before_score": base.final_score,
        "before_grade": base.grade.value,
        "after_score": round(after_score, 2),
        "restored_points": round(restored, 2),
        "rule": f"{applied.get('name', '')}：{applied.get('note', '')}".strip("："),
        "ratio": float(applied["restore_ratio"]),
        "affected_points": round(base_points, 2),
        "tiers": detail_tiers,
        "note": "整体守信修复另可按连续无失信月份每月+1分，上限11分，需人工复核确认适用性。",
    }


def indicators() -> dict:
    """把规则库里的扣分指标、阻断评 A 情形、修复规则原样吐给前端。

    为什么不让前端写死一份：扣分指标与修复比例是政策口径，
    两处各写一份必然漂移。前端只负责展示，口径以 JSON 为唯一来源。
    """
    return {
        "meta": _RULES.get("meta", {}),
        "items": [
            {
                "id": item["id"],
                "name": item["name"],
                "deduct": item["deduct"],
                "unit": item["unit"],
                "clause": item.get("clause", ""),
                "note": item.get("note", ""),
            }
            for item in _RULES.get("deduction_items", [])
        ],
        "no_a_conditions": _RULES.get("no_a_conditions", []),
        "repair_rules": _RULES.get("repair_rules", []),
        "review_timeline": _RULES.get("review_timeline", {}),
    }
