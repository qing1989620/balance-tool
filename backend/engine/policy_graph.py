"""政策知识图谱。

节点是政策文件，边有三类：
    cites       A 的正文提到 B 的核心概念（引用/依据）
    supersedes  A 明确废止或替代 B
    refines     A 与 B 主题相同但 A 更具体（弱推断，仅在同主题且年份更晚时建立）

设计取舍：
- 不做实体级图谱（条款粒度），因为条款边需要人工标注，成本过高；
  文件级图谱已经能回答"哪些是基础性政策、谁依赖谁"。
- supersedes 用"废止/失效 + 邻近共现"检测，误报率高，因此单独标 `confidence`。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "policies_corpus"

# 标题里去掉的通用词，剩下的作为"核心概念"
STOP_FRAGMENTS = [
    "中华人民共和国", "关于", "的公告", "的通知", "的通知（", "的决定", "的决定（",
    "国务院", "财政部", "税务总局", "国家税务总局", "进一步", "有关", "若干",
    "实施", "印发", "现将", "如下", "办法", "规定", "意见",
]

SUPERSEDE_MARKERS = ["废止", "失效", "停止执行", "予以废止", "同时废止"]


@dataclass
class Node:
    id: str
    title: str
    audience: str
    year: int
    chars: int
    keywords: list[str] = field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "title": self.title, "audience": self.audience,
            "year": self.year, "chars": self.chars,
            "keywords": self.keywords, "in_degree": self.in_degree, "out_degree": self.out_degree,
        }


@dataclass
class Edge:
    source: str
    target: str
    kind: str          # cites | supersedes | refines
    confidence: float
    evidence: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source, "target": self.target, "kind": self.kind,
            "confidence": round(self.confidence, 2), "evidence": self.evidence[:60],
        }


def _keywords(title: str) -> list[str]:
    """从标题提取核心概念词。

    必须含至少两个连续汉字，排除"2026年"这类纯数字词——它们会在所有政策里命中。
    """
    t = title
    for frag in STOP_FRAGMENTS:
        t = t.replace(frag, " ")
    parts = [p.strip() for p in re.split(r"[（）()、，,\s]+", t) if len(p.strip()) >= 4]
    parts = [p for p in parts if re.search(r"[\u4e00-\u9fa5]{2,}", p)]
    parts.sort(key=len, reverse=True)
    return [p for p in parts[:2] if len(p) <= 20] or []


def _year_of(title: str, text: str) -> int:
    m = re.search(r"(20\d{2})\s*年", title)
    if m:
        return int(m.group(1))
    m = re.search(r"(20\d{2})\s*年", text[:400])
    return int(m.group(1)) if m else 0


def build() -> dict[str, Any]:
    index = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    nodes: dict[str, Node] = {}
    texts: dict[str, str] = {}

    for item in index:
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        texts[item["id"]] = text
        nodes[item["id"]] = Node(
            id=item["id"], title=item["title"], audience=item["audience"],
            year=_year_of(item["title"], text), chars=len(text),
            keywords=_keywords(item["title"]),
        )

    CITE_CONTEXT = ("依据", "按照", "根据", "执行", "适用", "规定", "本办法", "本公告")

    def _in_cite_context(text: str, pos: int) -> bool:
        window = text[max(0, pos - 90): pos + 90]
        return any(w in window for w in CITE_CONTEXT)

    edges: list[Edge] = []
    for src_id, src_text in texts.items():
        for dst_id, dst in nodes.items():
            if src_id == dst_id:
                continue

            # 优先：全称出现（准确）
            full_hit = len(dst.title) >= 8 and dst.title in src_text
            hit = None
            confidence = 0.0
            if full_hit:
                hit = dst.title
                confidence = 0.9
            else:
                # 关键词匹配要求：长度 ≥6、含中文、且出现在引用语境中
                for kw in dst.keywords:
                    if not kw or len(kw) < 6 or kw not in src_text:
                        continue
                    pos = src_text.find(kw)
                    if _in_cite_context(src_text, pos):
                        hit, confidence = kw, 0.6
                        break
            if not hit:
                continue

            # 检测废止：必须同主题，且标记词 ±60 字内出现对方全称或长关键词
            supersede = False
            evidence = ""
            src_node = nodes[src_id]
            same_topic = bool(set(src_node.keywords) & set(dst.keywords))
            probe = dst.title if full_hit else (hit if len(hit) >= 6 else "")
            if same_topic and probe:
                for marker in SUPERSEDE_MARKERS:
                    for m in re.finditer(marker, src_text):
                        window = src_text[max(0, m.start() - 60): m.start() + 60]
                        if probe in window:
                            supersede = True
                            evidence = window.replace("\n", " ")
                            break
                    if supersede:
                        break

            if supersede:
                edges.append(Edge(src_id, dst_id, "supersedes", 0.8, evidence))
                continue

            # 同主题且年份更晚、篇幅更短 → 弱推断为细化
            src = nodes[src_id]
            same_topic = bool(set(src.keywords) & set(dst.keywords))
            if same_topic and src.year > dst.year and src.chars < dst.chars:
                edges.append(Edge(src_id, dst_id, "refines", 0.45, f"同主题，{src.year} 年晚于 {dst.year} 年且更短"))
            else:
                edges.append(Edge(src_id, dst_id, "cites", confidence, f"正文出现「{hit}」"))

    for e in edges:
        if e.source in nodes:
            nodes[e.source].out_degree += 1
        if e.target in nodes:
            nodes[e.target].in_degree += 1

    ranked = sorted(nodes.values(), key=lambda n: (-n.in_degree, -n.chars))
    return {
        "nodes": [n.to_dict() for n in nodes.values()],
        "edges": [e.to_dict() for e in edges],
        "stats": {
            "nodes": len(nodes),
            "edges": len(edges),
            "cites": sum(1 for e in edges if e.kind == "cites"),
            "supersedes": sum(1 for e in edges if e.kind == "supersedes"),
            "refines": sum(1 for e in edges if e.kind == "refines"),
        },
        "most_cited": [
            {"title": n.title, "in_degree": n.in_degree} for n in ranked[:6]
        ],
    }


if __name__ == "__main__":
    import pprint

    pprint.pprint(build()["stats"])
    print()
    for row in build()["most_cited"]:
        print(f"  入度 {row['in_degree']:2d}  {row['title'][:40]}")
