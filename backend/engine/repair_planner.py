"""通用信用修复规划器。

解决的问题：
    旧的三路径只修 D03（社保欠缴），D01/D02/D04/D05/D06 的企业没有“修复路径”。
    本模块把每个扣分项拆成“可选修复动作”，在预算约束下选择一组动作，
    使修复后的净现金流（可退税额 - 修复成本 - 资金占用）最大。

为什么用精确分支枚举而不是直接上 CP-SAT：
    D01–D06 最多 6 个扣分项，每项 3 个自动档位（3 日/30 日/超 30 日），
    状态空间 ≤ 4^6 = 4096，精确枚举比引入 OR-Tools 更透明、可复核、无新依赖。
    如果未来动作数扩到几十个，再把 `_search` 换成 CP-SAT 即可，接口不变。

边界：
- 不发明成本：D03 用社保欠缴金额；其他项必须由调用方传 costs，否则按 0 计并明确提示
  “未提供成本的整改项按 0 元计，净现金流会高估”；
- 不发明前置关系：prerequisites 由调用方传；未传则默认无前置；
- 修复比例只取规则库 repair_rules 里 auto_apply=true 的档位；40% 档需人工认定，不自动选。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import product
from typing import Any

from engine import credit as credit_engine
from engine import refund as refund_engine
from engine.models import EnterpriseProfile
from engine.rules import load_rule_set

_RULE_SET = load_rule_set("credit")


@dataclass(frozen=True)
class RepairAction:
    """针对一个扣分项的一条修复动作（含档位）。"""

    item_id: str
    item_name: str
    tier_id: str
    tier_name: str
    ratio: float
    days: int
    cost: float
    cost_source: str
    points_restored: float
    requires: list[str] = field(default_factory=list)
    note: str = ""

    @property
    def key(self) -> str:
        return f"{self.item_id}:{self.tier_id}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "item_id": self.item_id,
            "item_name": self.item_name,
            "tier_id": self.tier_id,
            "tier_name": self.tier_name,
            "ratio": round(self.ratio, 3),
            "days": self.days,
            "cost": round(self.cost, 2),
            "cost_source": self.cost_source,
            "points_restored": round(self.points_restored, 2),
            "requires": list(self.requires),
            "note": self.note,
        }


def _auto_tiers() -> list[dict[str, Any]]:
    """取规则库里可自动套用的修复档位，按天数从短到长。"""
    tiers = []
    for rule in _RULE_SET.raw.get("repair_rules", []):
        ratio = rule.get("restore_ratio")
        if ratio is None or not rule.get("auto_apply", True):
            continue
        days = rule.get("max_days")
        tiers.append(
            {
                "id": rule.get("id", ""),
                "name": rule.get("name", ""),
                "ratio": float(ratio),
                "days": int(days) if days is not None else 31,
                "note": rule.get("note", ""),
            }
        )
    return sorted(tiers, key=lambda item: (item["days"], -item["ratio"]))


def _action_cost(
    profile: EnterpriseProfile,
    item_id: str,
    costs: dict[str, float] | None,
) -> tuple[float, str]:
    if costs and item_id in costs:
        return max(0.0, float(costs[item_id])), "override"
    if item_id == "D03":
        return max(0.0, float(profile.social_insurance_arrears)), "arrears"
    return 0.0, "not_provided"


def build_actions(
    profile: EnterpriseProfile,
    costs: dict[str, float] | None = None,
    prerequisites: dict[str, list[str]] | None = None,
) -> list[RepairAction]:
    """为当前扣分项生成所有可自动套用的修复动作。"""
    base = credit_engine.evaluate(profile)
    tiers = _auto_tiers()
    prerequisites = prerequisites or {}
    actions: list[RepairAction] = []

    for detail in base.deduction_details:
        if detail.points <= 0:
            continue
        cost, cost_source = _action_cost(profile, detail.item_id, costs)
        for tier in tiers:
            actions.append(
                RepairAction(
                    item_id=detail.item_id,
                    item_name=detail.name,
                    tier_id=tier["id"],
                    tier_name=tier["name"],
                    ratio=tier["ratio"],
                    days=tier["days"],
                    cost=cost,
                    cost_source=cost_source,
                    points_restored=detail.points * tier["ratio"],
                    requires=list(prerequisites.get(detail.item_id, [])),
                    note=tier["note"],
                )
            )
    return actions


def _combo_payload(
    selected: list[RepairAction],
    score_result: Any,
    refund_result: Any,
    total_cost: float,
    capital_cost: float,
    days: int,
    application_on: date,
) -> dict[str, Any]:
    return {
        "selected": [action.to_dict() for action in selected],
        "item_ids": [action.item_id for action in selected],
        "action_keys": [action.key for action in selected],
        "cost": round(total_cost, 2),
        "capital_cost": round(capital_cost, 2),
        "days": days,
        "application_on": application_on.isoformat(),
        "restored_points": round(sum(action.points_restored for action in selected), 2),
        "score": round(score_result.final_score, 2),
        "grade": score_result.grade.value,
        "refund": round(refund_result.refundable_amount, 2),
        "refund_eligible": refund_result.eligible,
        "net": round(refund_result.refundable_amount - total_cost - capital_cost, 2),
        "feasible": refund_result.eligible,
    }


def plan(
    profile: EnterpriseProfile,
    budget: float | None = None,
    as_of: date | None = None,
    costs: dict[str, float] | None = None,
    prerequisites: dict[str, list[str]] | None = None,
    max_actions: int | None = None,
    capital_rate: float = 0.06,
    top_n: int = 10,
) -> dict[str, Any]:
    """在预算约束下选择修复动作，返回最优解与候选前沿。

    budget=None 表示不限预算；budget=0 只允许零成本动作。
    costs 未提供的非 D03 项目按 0 计，结果会高估净现金流，notes 会明确提示。
    """
    base_day = as_of or date.today()
    budget_value = None if budget is None else max(0.0, float(budget))
    base_credit = credit_engine.evaluate(profile)
    base_refund = refund_engine.evaluate(profile, base_credit.grade, as_of=base_day)

    actions = build_actions(profile, costs=costs, prerequisites=prerequisites)
    by_item: dict[str, list[RepairAction]] = {}
    for action in actions:
        by_item.setdefault(action.item_id, []).append(action)
    item_ids = sorted(by_item)
    action_limit = len(item_ids) if max_actions is None else max(0, int(max_actions))

    candidates: list[dict[str, Any]] = []
    # 每个扣分项：不修，或选一个档位
    options = [[None, *by_item[item_id]] for item_id in item_ids]
    for combo in product(*options):
        selected = [action for action in combo if action is not None]
        if len(selected) > action_limit:
            continue
        total_cost = sum(action.cost for action in selected)
        if budget_value is not None and total_cost > budget_value:
            continue
        selected_items = {action.item_id for action in selected}
        if any(not set(action.requires).issubset(selected_items) for action in selected):
            continue

        restored = sum(action.points_restored for action in selected)
        score_result = credit_engine.evaluate(profile, extra_score=restored)
        days = max((action.days for action in selected), default=0)
        application_on = base_day + timedelta(days=days)
        refund_result = refund_engine.evaluate(profile, score_result.grade, as_of=application_on)
        capital_cost = total_cost * capital_rate * days / 365.0
        candidates.append(
            _combo_payload(
                selected,
                score_result,
                refund_result,
                total_cost,
                capital_cost,
                days,
                application_on,
            )
        )

    feasible = [item for item in candidates if item["feasible"]]
    best_pool = feasible or candidates
    best = max(best_pool, key=lambda item: item["net"]) if best_pool else None

    # 只返回按净现金流排序的前 top_n 个候选，避免前端拿到 4096 条。
    candidates.sort(key=lambda item: (-item["net"], item["cost"]))
    frontier = candidates[: max(1, int(top_n))]

    notes: list[str] = []
    missing_cost = sorted(
        {
            action.item_id
            for action in actions
            if action.cost_source == "not_provided" and action.cost == 0
        }
    )
    if missing_cost:
        notes.append(
            f"以下整改项未提供成本，按 0 元计：{', '.join(missing_cost)}；"
            "净现金流会高估，请补充成本后重算。"
        )
    if best is not None and not best["feasible"]:
        notes.append("当前没有满足退税资格的修复组合，最优解仅按净现金流排序，需先处理硬阻断项。")
    if budget_value is not None:
        notes.append(f"预算上限 {budget_value:,.2f} 元；预算内无可行解时会返回净现金流最高的候选。")
    notes.append("修复比例取自规则库 auto_apply=true 的档位；40% 档需主管机关认定，未自动套用。")

    return {
        "as_of": base_day.isoformat(),
        "budget": budget_value,
        "base": {
            "score": round(base_credit.final_score, 2),
            "grade": base_credit.grade.value,
            "refund": round(base_refund.refundable_amount, 2),
            "refund_eligible": base_refund.eligible,
        },
        "items": item_ids,
        "actions": [action.to_dict() for action in actions],
        "best": best,
        "frontier": frontier,
        "candidate_count": len(candidates),
        "notes": notes,
        "policy_citations": [
            "国家税务总局公告2025年第12号：信用修复档位与整体守信修复",
            "财政部 税务总局公告2025年第7号：留抵退税分档",
            "国家税务总局公告2025年第20号：以申请时信用级别确定资格",
        ],
    }
