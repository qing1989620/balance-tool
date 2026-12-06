"""PCI v2：Bradley–Terry 成对比较 + bootstrap 置信区间 + 特征画像。

为什么不再调权重：
- 旧 PCI 的六个/七个指标合成与人工评分的相关 0.515–0.529；
  `pci_calibration.json` 显示把概念维度权重从 0.15 调到 0.2 只到 0.531，
  继续调权重是无效工作。
- 2026 年法律 AI 评测的常见做法是：让评分者做成对比较，用 Bradley–Terry
  估计相对难度，再用 bootstrap 报告不确定性。成对比较比“打 1–10 分”更稳，
  因为它只要求“A 比 B 难”，不要求评分者共享同一把尺子。

数据来源：
- `backend/data/llm_ratings.json` 已有 5 位评分者 × 29 份政策的 1–10 分。
  这里把每位评分者的分数转成两两胜负（同分跳过），再拟合 BT。
- BT 分数是“相对难度”，不是绝对分；映射到 0–100 仅便于展示。

边界：
- 没有中文依存句法分析器，`clause_depth` 仍是分句深度代理，不冒充“依存深度”；
- `definition_density` 是定义性表述密度，不是完整定义链；
- `reference_centrality` 来自文件级引用图的入度，不是条款级 PageRank；
- BT 由评分者分数导出，不是新的独立标注，不能反过来证明评分者有效。
"""

from __future__ import annotations

import json
import math
import random
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from engine import pci as old_pci
from engine import policy_graph

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RATINGS = ROOT / "data" / "llm_ratings.json"
DEFAULT_CORPUS = ROOT / "data" / "policies_corpus"

DEFINITION_RE = re.compile(r"(所称|是指|本办法所称|本公告所称|以下称|包括下列)")
_TIE_EPS = 1e-12


def _chars(text: str) -> int:
    return max(1, len(re.sub(r"\s+", "", text)))


@lru_cache(maxsize=1)
def centrality_map() -> dict[str, float]:
    """文件级引用图的入度，归一化到 0–1。"""
    graph = policy_graph.build()
    nodes = graph.get("nodes", [])
    if not nodes:
        return {}
    max_in = max((int(node.get("in_degree", 0)) for node in nodes), default=0) or 1
    return {node["id"]: round(int(node.get("in_degree", 0)) / max_in, 4) for node in nodes}


def extract_features(text: str, doc_id: str | None = None) -> dict[str, Any]:
    """抽取特征；旧 PCI 作为 `prior_score` 保留，不与 BT 混为一个分数。"""
    base = old_pci.analyze(text)
    chars = _chars(text)
    per_k = 1000.0 / chars
    definitions = len(DEFINITION_RE.findall(text))
    features = {
        "condition_density": round(base.metrics["cond_per_k"], 3),
        "exception_density": round(base.metrics["exc_per_k"], 3),
        "cross_ref_density": round(base.metrics["ref_per_k"], 3),
        "numeric_density": round(base.metrics["num_per_k"], 3),
        "concept_load": round(base.metrics["concept_load"], 3),
        "definition_density": round(definitions * per_k, 3),
        "clause_depth": round(base.metrics["depth"], 3),
        "reference_centrality": centrality_map().get(doc_id or "", 0.0),
    }
    return {
        "doc_id": doc_id,
        "chars": chars,
        "features": features,
        "prior_score": round(base.score, 2),
        "prior_level": base.level,
    }


def _fit_strengths(items: list[str], comparisons: list[tuple[str, str]]) -> dict[str, float]:
    """Bradley–Terry 的 MM 迭代；无比较时返回均等强度。"""
    wins: dict[str, float] = {item: 0.0 for item in items}
    opponents: dict[str, list[str]] = defaultdict(list)
    for winner, loser in comparisons:
        if winner not in wins or loser not in wins:
            continue
        wins[winner] += 1.0
        opponents[winner].append(loser)
        opponents[loser].append(winner)

    strengths = {item: 1.0 for item in items}
    if not comparisons:
        return strengths

    for _ in range(200):
        updated: dict[str, float] = {}
        for item in items:
            denom = sum(1.0 / (strengths[item] + strengths[other]) for other in opponents[item])
            updated[item] = (wins[item] + 0.5) / denom if denom > 0 else 0.5
        # BT 只有相对强度可识别；固定几何均值为 1，避免数值漂移。
        log_mean = sum(math.log(max(value, _TIE_EPS)) for value in updated.values()) / len(updated)
        scale = math.exp(log_mean)
        previous = strengths
        strengths = {item: max(value / scale, _TIE_EPS) for item, value in updated.items()}
        if max(abs(strengths[item] - previous[item]) for item in items) < 1e-10:
            break
    return strengths


def _to_scores(strengths: dict[str, float]) -> dict[str, float]:
    """固定 logistic 映射，不用每次 min-max。

    BT 只有相对强度；如果每个 bootstrap 样本内部做 min-max，第一名永远是 100、
    最后一名永远是 0，置信区间会在两端退化。固定以 log-strength=0（几何均值=1）
    为 50 分，bootstrap 之间才有共同尺度，CI 才有意义。
    """
    scores = {}
    for item, value in strengths.items():
        log_strength = math.log(max(value, _TIE_EPS))
        scores[item] = round(100.0 / (1.0 + math.exp(-log_strength)), 2)
    return scores


def _comparisons_by_rater(rows: list[dict[str, Any]], persons: int) -> list[list[tuple[str, str]]]:
    """把每位评分者的 1–10 分转成两两胜负；同分跳过。"""
    by_rater: list[list[tuple[str, str]]] = []
    for index in range(persons):
        comparisons: list[tuple[str, str]] = []
        for left in rows:
            left_score = left["llm_ratings"][index]["score"]
            if left_score <= 0:
                continue
            for right in rows:
                if left["id"] == right["id"]:
                    continue
                right_score = right["llm_ratings"][index]["score"]
                if right_score <= 0 or left_score == right_score:
                    continue
                if left_score > right_score:
                    comparisons.append((left["id"], right["id"]))
        by_rater.append(comparisons)
    return by_rater


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(len(ordered) * q)))
    return ordered[index]


def build(
    ratings_path: Path | None = None,
    corpus_dir: Path | None = None,
    bootstrap: int = 200,
    seed: int = 42,
) -> dict[str, Any]:
    """拟合 BT、bootstrap 置信区间，并输出每份政策的特征画像。"""
    ratings_path = ratings_path or DEFAULT_RATINGS
    corpus_dir = corpus_dir or DEFAULT_CORPUS
    data = json.loads(ratings_path.read_text(encoding="utf-8"))
    rows = data.get("rows", [])
    persons = len(data.get("persons", []))
    items = [row["id"] for row in rows]

    by_rater = _comparisons_by_rater(rows, persons)
    all_comparisons = [pair for group in by_rater for pair in group]
    strengths = _fit_strengths(items, all_comparisons)
    scores = _to_scores(strengths)

    # bootstrap：重采样评分者（含重复），而不是重采样文档；
    # 评分者是主要方差来源，文档是固定的 29 份语料。
    rng = random.Random(seed)
    bootstrap_scores: dict[str, list[float]] = {item: [] for item in items}
    for _ in range(max(0, int(bootstrap))):
        if not by_rater:
            break
        chosen = [rng.randrange(len(by_rater)) for _ in range(len(by_rater))]
        sampled = [pair for index in chosen for pair in by_rater[index]]
        sampled_strengths = _fit_strengths(items, sampled)
        sampled_scores = _to_scores(sampled_strengths)
        for item in items:
            bootstrap_scores[item].append(sampled_scores[item])

    feature_rows: list[dict[str, Any]] = []
    for row in rows:
        path = corpus_dir / f"{row['id']}.txt"
        if not path.exists():
            continue
        item = extract_features(path.read_text(encoding="utf-8"), doc_id=row["id"])
        item.update(
            {
                "id": row["id"],
                "title": row["title"],
                "bt_score": scores[row["id"]],
                "ci_low": round(_percentile(bootstrap_scores[row["id"]], 0.05), 2),
                "ci_high": round(_percentile(bootstrap_scores[row["id"]], 0.95), 2),
                "llm_mean": row["llm_mean"],
                "old_pci": row["pci"],
            }
        )
        feature_rows.append(item)

    bt_values = [row["bt_score"] for row in feature_rows]
    feature_values = {
        key: [row["features"][key] for row in feature_rows]
        for key in feature_rows[0]["features"]
    } if feature_rows else {}
    correlations = {
        "bt_vs_old_pci": old_pci.spearman(bt_values, [row["old_pci"] for row in feature_rows]),
        **{
            f"bt_vs_{key}": old_pci.spearman(bt_values, values)
            for key, values in feature_values.items()
        },
    }

    return {
        "schema": "pci-v2/v1",
        "documents": len(feature_rows),
        "persons": persons,
        "bootstrap": int(bootstrap),
        "method": "Bradley–Terry from pairwise rater comparisons; bootstrap over raters; fixed logistic 0–100",
        "rows": sorted(feature_rows, key=lambda item: -item["bt_score"]),
        "correlations": correlations,
        "notes": [
            "BT 分数是相对难度；0–100 用固定 logistic 映射（几何均值=50），不是绝对分。",
            "两两胜负由 5 位评分者的 1–10 分导出，同分跳过；不是新的独立标注。",
            "bootstrap 重采样评分者，CI 反映评分者视角差异；29 份样本仍偏小。",
            "clause_depth 是分句深度代理；definition_density 是定义性表述密度；reference_centrality 是文件级入度。",
            "旧 PCI 保留为 prior_score 与对照，不与 BT 混成一个分数。",
        ],
        "policy_citations": [
            "Bradley & Terry (1952), Rank Analysis of Incomplete Block Designs",
            "AI-assisted pairwise comparison + Bradley–Terry (2026), SSRN 6463400",
        ],
    }


def analyze_text(text: str) -> dict[str, Any]:
    """对任意文本做 PCI v2 特征画像；没有评分对时只返回 prior，不伪造 BT。"""
    result = extract_features(text)
    result["bt_score"] = None
    result["note"] = "未参与成对比较集，不能生成 BT 分数；仅返回特征画像与旧 PCI 先验。"
    return result
