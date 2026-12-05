"""政策知识图谱（两层：政策 → 规则库 → 可享权益）。

为什么要比 policy_graph 多一层：
文件级的"谁引用谁"只回答了阅读顺序，回答不了"这条政策对我有什么用"。
企业真正关心的是 政策 → 被建模成什么规则 → 对应哪项权益。

所以这里把三类节点连起来：
    policy  政策原文（29 份语料）
    rule    规则库条目（4 套，带文号与核验日期）
    right   可计算/可申请的权益（留抵退税、信用等级、残保金、个税扣除）

边界：没有建模的政策如实标 unmodeled，**不画虚线假装覆盖**。
权益节点只写定性描述，金额必须到对应引擎里算。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from engine import policy_graph
from engine.rule_audit import MODELLED_POLICIES, RULE_LIKE, RULE_SOURCES

ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"

# 规则库 → 权益。只列规则里明确提到的，不额外发明。
_RIGHTS: dict[str, dict[str, Any]] = {
    "credit_rules": {
        "id": "right-credit",
        "title": "信用等级与凭级权益",
        "desc": "A/B 级是留抵退税、发票额度、银税互动的共同前置条件",
        "clause": "国家税务总局公告2025年第12号",
    },
    "refund_rules": {
        "id": "right-refund",
        "title": "增值税期末留抵退税",
        "desc": "A/B 级 + 五项资格 + 行业分档，可退金额由引擎计算",
        "clause": "财政部 税务总局公告2025年第7号",
    },
    "individual_rules": {
        "id": "right-individual",
        "title": "个人所得税扣除与优惠",
        "desc": "七项专项附加扣除、年终奖计税方式、重点群体扣减",
        "clause": "个人所得税法及专项附加扣除暂行办法",
    },
    "employer_rules": {
        "id": "right-employer",
        "title": "用工与注册资本合规",
        "desc": "残保金分档减缴、注册资本五年实缴倒计时",
        "clause": "财政部公告2023年第8号；国务院令第784号",
    },
}


def _rule_meta(name: str) -> dict[str, Any]:
    path = RULES_DIR / f"{name}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("meta", {})


def build() -> dict[str, Any]:
    base = policy_graph.build()
    index = json.loads((ROOT / "data" / "policies_corpus" / "index.json").read_text(encoding="utf-8"))
    title_of = {item["id"]: item["title"] for item in index}

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    for node in base["nodes"]:
        pid = node["id"]
        if pid in MODELLED_POLICIES:
            coverage = "modelled"
        elif pid in RULE_LIKE:
            coverage = "rule_like_unmodelled"
        else:
            coverage = "narrative"
        nodes.append(
            {
                "id": pid,
                "type": "policy",
                "title": node["title"],
                "audience": node["audience"],
                "year": node["year"],
                "chars": node["chars"],
                "coverage": coverage,
                "in_degree": node["in_degree"],
            }
        )

    for rule_name, policy_ids in RULE_SOURCES.items():
        meta = _rule_meta(rule_name)
        rid = f"rule-{rule_name.replace('_rules', '')}"
        nodes.append(
            {
                "id": rid,
                "type": "rule",
                "title": {
                    "credit_rules": "信用评价规则库",
                    "refund_rules": "留抵退税规则库",
                    "individual_rules": "个税规则库",
                    "employer_rules": "用工与资本规则库",
                }.get(rule_name, rule_name),
                "version": meta.get("version", ""),
                "effective_from": meta.get("effective_from", ""),
                "verified_at": meta.get("verified_at", ""),
                "source": meta.get("source", ""),
                "policy_count": len(policy_ids),
            }
        )
        for pid in policy_ids:
            if pid in title_of:
                edges.append(
                    {
                        "source": pid,
                        "target": rid,
                        "kind": "models",
                        "confidence": 1.0,
                        "evidence": "人工维护的规则来源映射（rule_audit.RULE_SOURCES）",
                    }
                )

        right = _RIGHTS.get(rule_name)
        if right:
            if not any(n["id"] == right["id"] for n in nodes):
                nodes.append({"id": right["id"], "type": "right", **{k: v for k, v in right.items() if k != "id"}})
            edges.append(
                {
                    "source": rid,
                    "target": right["id"],
                    "kind": "supports",
                    "confidence": 1.0,
                    "evidence": "规则库对应权益（引擎按此规则计算）",
                }
            )

    # 保留原文引用关系，但只保留两端都在图中的边
    ids = {n["id"] for n in nodes}
    for edge in base["edges"]:
        if edge["source"] in ids and edge["target"] in ids:
            edges.append(
                {
                    "source": edge["source"],
                    "target": edge["target"],
                    "kind": edge["kind"],
                    "confidence": edge["confidence"],
                    "evidence": edge["evidence"],
                }
            )

    unmodelled = [n for n in nodes if n["type"] == "policy" and n["coverage"] == "rule_like_unmodelled"]
    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "policies": sum(1 for n in nodes if n["type"] == "policy"),
            "rules": sum(1 for n in nodes if n["type"] == "rule"),
            "rights": sum(1 for n in nodes if n["type"] == "right"),
            "modelled": sum(1 for n in nodes if n.get("coverage") == "modelled"),
            "rule_like_unmodelled": len(unmodelled),
            "edges": len(edges),
        },
        "gaps": [{"id": n["id"], "title": n["title"]} for n in unmodelled],
        "note": "图谱只连「已建模」的政策；未建模的不会画成虚线，而是如实出现在 gaps 里。",
    }


if __name__ == "__main__":
    import pprint

    pprint.pprint(build()["stats"])
