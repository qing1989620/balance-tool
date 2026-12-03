"""政策文本复杂度指数（Policy Complexity Index）。

把"看不懂"变成可复现的度量。六个可自动计算的指标，对数压缩后加权合成 0–100 分。
用途是排序：哪几条政策最该被工具化。

设计取舍：
- 归一化用固定参照值而非语料集内 min-max，保证单份文件也能算、且跨批次可比。
- 权重不追求"最优"，追求可解释：条件与嵌套占一半，因为它们决定要不要分支判断。
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

# ---- 词典 ----

CONDITION_WORDS = [
    "应当", "应", "符合", "不超过", "不得", "可以", "如需", "若", "如果",
    "凡", "满足下列", "具备下列", "按照", "依据", "限于", "仅限",
]

EXCEPTION_WORDS = [
    "除外", "不适用", "不包含", "不含", "另有规定", "但书", "除…外",
    "例外", "不在此列", "另行规定",
]

# 领域术语：命中即计入术语密度
TERMS = [
    "进项", "销项", "留抵", "起评分", "纳税信用", "纳税缴费信用", "评价指标",
    "扣分", "复评", "修复", "增量留抵", "存量留抵", "即征即退", "先征后返",
    "免抵退", "加计抵减", "专项附加扣除", "综合所得", "汇算清缴", "预扣预缴",
    "社保费", "非税收入", "残保金", "认缴", "实缴", "一般计税", "简易计税",
]

# 文号：如「国家税务总局公告2025年第12号」「财税〔2023〕15号」
DOC_NO_PATTERN = re.compile(
    r"[（(]?\s*(?:国家)?(?:税务)?(?:总局)?(?:公告|令|通知|办法)?\s*"
    r"(?:20\d{2})\s*年?\s*第?\s*\d+\s*号\s*[）)]?"
)
CROSS_REF_PATTERN = re.compile(r"(?:按照|依据|根据|参照)[^。；]{0,30}(?:规定|办法|公告|通知)")

# 数值阈值：金额、比例、期限
NUMBER_PATTERN = re.compile(
    r"\d+(?:\.\d+)?\s*(?:万元|亿元|元|%|％|个月|日|天|年|倍|户|人|份)"
)

SENTENCE_SPLIT = re.compile(r"[。；！？\n]+")
CLAUSE_SPLIT = re.compile(r"[，,、]")

# ---- 归一化参照：log1p(参照值) 对应满分 ----
REFERENCE = {
    "cond_per_k": 40.0,
    "depth": 3.2,
    "exc_per_k": 4.0,
    "ref_per_k": 6.0,
    "num_per_k": 25.0,
    "term_ratio": 0.10,
}

WEIGHTS = {
    "cond_per_k": 0.30,
    "depth": 0.22,
    "exc_per_k": 0.20,
    "ref_per_k": 0.14,
    "num_per_k": 0.09,
    "term_ratio": 0.05,
}

LEVELS = [
    (30.0, "易读", "可直接以问答形式提供"),
    (55.0, "中等", "需要要点摘要与常见误区提示"),
    (75.0, "复杂", "应做要素拆解与计算器"),
    (100.1, "极复杂", "必须工具化，人工解读成本过高"),
]


@dataclass
class PCIResult:
    score: float
    level: str
    advice: str
    metrics: dict[str, float] = field(default_factory=dict)
    normalized: dict[str, float] = field(default_factory=dict)
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 1),
            "level": self.level,
            "advice": self.advice,
            "metrics": {k: round(v, 3) for k, v in self.metrics.items()},
            "normalized": {k: round(v, 3) for k, v in self.normalized.items()},
            "stats": self.stats,
        }


def _count_any(text: str, words: list[str]) -> int:
    return sum(text.count(w) for w in words)


def _clause_depth(text: str) -> float:
    """估计条件嵌套深度。

    以句为单位，统计并列或从属连接词在同句中的出现次数，加一作为该句层级。
    取 P75：多数句子结构简单，但决定理解成本的是那批复杂句。
    """
    depths: list[int] = []
    for sent in SENTENCE_SPLIT.split(text):
        if len(sent) < 10:
            continue
        depth = 1
        for marker in ("且", "并且", "其中", "同时", "并", "以及"):
            depth += sent.count(marker)
        # 分句越多，条件越可能并列
        depth += max(0, len(CLAUSE_SPLIT.split(sent)) - 3) // 3
        depths.append(min(depth, 8))
    if not depths:
        return 1.0
    depths.sort()
    # 用 P75 而非中位数：多数句子结构简单，但决定理解成本的是那批复杂句
    idx = min(len(depths) - 1, int(len(depths) * 0.75))
    return float(depths[idx])


def _normalize(key: str, value: float) -> float:
    ref = REFERENCE[key]
    if ref <= 0:
        return 0.0
    raw = math.log1p(max(0.0, value)) / math.log1p(ref)
    return max(0.0, min(1.0, raw))


def analyze(text: str) -> PCIResult:
    """计算单份政策的复杂度指数。"""
    clean = re.sub(r"\s+", "", text)
    chars = max(1, len(clean))
    per_k = 1000.0 / chars

    cond = _count_any(text, CONDITION_WORDS) * per_k
    depth = _clause_depth(text)
    exc = _count_any(text, EXCEPTION_WORDS) * per_k
    ref = (len(DOC_NO_PATTERN.findall(text)) + len(CROSS_REF_PATTERN.findall(text))) * per_k
    num = len(NUMBER_PATTERN.findall(text)) * per_k
    term_hits = sum(text.count(t) * len(t) for t in TERMS)
    term_ratio = term_hits / chars

    metrics = {
        "cond_per_k": cond,
        "depth": depth,
        "exc_per_k": exc,
        "ref_per_k": ref,
        "num_per_k": num,
        "term_ratio": term_ratio,
    }
    normalized = {k: _normalize(k, v) for k, v in metrics.items()}
    score = 100.0 * sum(WEIGHTS[k] * normalized[k] for k in WEIGHTS)

    level, advice = "极复杂", "必须工具化，人工解读成本过高"
    for upper, name, hint in LEVELS:
        if score < upper:
            level, advice = name, hint
            break

    stats = {
        "chars": chars,
        "sentences": len([s for s in SENTENCE_SPLIT.split(text) if len(s) >= 10]),
        "doc_refs": len(DOC_NO_PATTERN.findall(text)),
        "cross_refs": len(CROSS_REF_PATTERN.findall(text)),
        "numbers": len(NUMBER_PATTERN.findall(text)),
        "terms": sum(text.count(t) for t in TERMS),
    }

    return PCIResult(
        score=score, level=level, advice=advice,
        metrics=metrics, normalized=normalized, stats=stats,
    )
