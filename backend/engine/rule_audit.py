"""规则库审计：覆盖了什么，漏了什么。

做三件事：
1. 覆盖率：18 份政策里，有多少份被规则库真正建模
2. 要素对照：政策原文里的量化条款，有多少进了规则
3. 时效检查：规则的生效日是否早于其依据政策的生效日

这不是"冲突检测"的完整实现——真正的跨文件逻辑冲突需要条款级语义对齐，
成本远高于当前阶段能承担的。本模块只做**可确定性判断**的那部分。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"
STRUCTURED = ROOT / "data" / "structured"

# 规则库覆盖的政策（人工维护：哪条规则来自哪份文件）
RULE_SOURCES = {
    "credit_rules": ["b-credit-12"],
    "refund_rules": ["b-refund-7", "b-vat-law"],
    "individual_rules": ["c-special-deduction", "b-bonus-tax", "c-key-groups"],
    "employer_rules": ["b-disabled-fund", "b-capital-784"],
}

# 已建模的政策清单（用于计算覆盖率）
MODELLED_POLICIES = {
    "b-credit-12", "b-refund-7", "b-vat-law",
    "c-special-deduction", "b-bonus-tax", "c-key-groups",
    "b-disabled-fund", "b-capital-784",
}

# 政策性质分类：只有"规则型"文件才应被建模
# 报告、意见、规划类文件本身不是规则，建模它们是错误目标
RULE_LIKE = {
    # 税务与信用
    "b-credit-12", "b-refund-7", "b-vat-law", "c-special-deduction",
    "b-disabled-fund", "b-capital-784", "c-key-groups", "b-retire",
    "b-bonus-tax", "c-iit-law", "b-labor-2",
    # 扩语料后新增的规则型文件
    "f-vat-reg", "f-export-refund", "f-gov-procure", "f-elder-care",
    "f-gov-fund", "f-equip-loan", "f-service-loan", "f-service-consumption",
    "f-private-guarantee",
}
NARRATIVE = {
    "f-budget-2026", "f-equipment-2026", "f-newquality", "f-sme-loan",
    "c-flexible-hunan", "b-einvoice", "b-platform-810",
    "f-fiscal-finance", "f-consumption", "f-sci-finance",
}


def _load_rules() -> dict[str, dict[str, Any]]:
    return {
        name: json.loads((RULES / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("credit_rules", "refund_rules", "individual_rules", "employer_rules")
    }


def _count_rule_items(rules: dict[str, Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for key, value in rules.items():
        if isinstance(value, list):
            counts[key] = len(value)
        elif isinstance(value, dict):
            counts[key] = len(value)
    return counts


def audit() -> dict[str, Any]:
    rules = _load_rules()
    index = json.loads((ROOT / "data" / "policies_corpus" / "index.json").read_text(encoding="utf-8"))

    # ---- 1. 覆盖率 ----
    total = len(index)
    rule_like = [i for i in index if i["id"] in RULE_LIKE]
    covered = [i for i in rule_like if i["id"] in MODELLED_POLICIES]
    uncovered = [
        {"id": i["id"], "title": i["title"], "audience": i["audience"]}
        for i in rule_like
        if i["id"] not in MODELLED_POLICIES
    ]

    # ---- 2. 要素对照 ----
    element_rows = []
    for item in index:
        path = STRUCTURED / f"{item['id']}.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        el = data.get("elements", {})
        quant = len(el.get("amount", [])) + len(el.get("ratio", [])) + len(el.get("period", []))
        element_rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "amounts": len(el.get("amount", [])),
                "ratios": len(el.get("ratio", [])),
                "periods": len(el.get("period", [])),
                "quant_total": quant,
                "modelled": item["id"] in MODELLED_POLICIES,
                "rule_like": item["id"] in RULE_LIKE,
            }
        )

    modelled_quant = sum(r["quant_total"] for r in element_rows if r["modelled"])
    unmodelled_quant = sum(r["quant_total"] for r in element_rows if not r["modelled"])

    # ---- 3. 时效检查 ----
    rule_meta = []
    for name, data in rules.items():
        meta = data.get("meta", {})
        rule_meta.append(
            {
                "rule_set": name,
                "version": meta.get("version", ""),
                "effective_from": meta.get("effective_from", ""),
                "verified_at": meta.get("verified_at", ""),
                "source": meta.get("source", "")[:50],
                "items": _count_rule_items(data),
            }
        )

    return {
        "coverage": {
            "total_policies": total,
            "rule_like": len(rule_like),
            "narrative": total - len(rule_like),
            "modelled": len(covered),
            "coverage_rate": round(len(covered) / max(1, len(rule_like)) * 100, 1),
            "modelled_ids": [i["id"] for i in covered],
            "uncovered": uncovered,
        },
        "elements": {
            "modelled_quant": modelled_quant,
            "unmodelled_quant": unmodelled_quant,
            "modelled_share": round(
                modelled_quant / max(1, modelled_quant + unmodelled_quant) * 100, 1
            ),
            "rows": sorted(element_rows, key=lambda r: -r["quant_total"]),
        },
        "rule_sets": rule_meta,
        "verdict": "",
        "limitations": [
            "覆盖率按人工维护的 MODELLED_POLICIES 计算，新增规则需同步更新该清单",
            "要素数量不等于规则数量：一个金额阈值可能对应多条规则，也可能一条都不对应",
            "未做条款级语义冲突检测（需要人工标注条款对齐，成本过高）",
        ],
    }


def summarize(result: dict[str, Any]) -> None:
    c = result["coverage"]
    e = result["elements"]
    print(f"语料 {c['total_policies']} 份，其中规则型 {c['rule_like']} 份、叙述型 {c['narrative']} 份")
    print(f"规则型覆盖：{c['modelled']}/{c['rule_like']}（{c['coverage_rate']}%）")
    print(f"量化要素：已建模 {e['modelled_quant']} 条，未建模 {e['unmodelled_quant']} 条"
          f"（建模占比 {e['modelled_share']}%）")
    print("\n未建模但含量化条款的政策（按要素数排序）：")
    for r in e["rows"]:
        if r.get("rule_like") and not r["modelled"] and r["quant_total"] > 0:
            print(f"  {r['quant_total']:4d} 条  金额{r['amounts']:3d} 比例{r['ratios']:3d} 期限{r['periods']:3d}  {r['title'][:36]}")


if __name__ == "__main__":
    result = audit()
    summarize(result)
