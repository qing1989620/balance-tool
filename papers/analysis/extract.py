"""从已下载 PDF 中抽取题录、摘要、关键词命中与候选公式，供逐篇拆解使用。"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "pdf"
LOG = ROOT / "analysis" / "download_log.json"

# 与平台六个方向对应的关键词词典
THEMES = {
    "政策复杂度": ["complexity", "complex", "compliance cost", "paperwork", "rules", "tax code", "statutory"],
    "信用与遵从": ["compliance", "evasion", "audit", "enforcement", "credit rating", "tax morale"],
    "退税与流动性": ["refund", "liquidity", "cash flow", "working capital", "VAT credit", "tax credit"],
    "行为与有限理性": ["behavior", "salience", "loss aversion", "nudge", "field experiment", "randomi"],
    "动态决策与最优停时": ["optimal stopping", "dynamic programming", "bellman", "intertemporal", "dynamic model"],
    "政策触达与分配": ["take-up", "take up", "uptake", "heterogeneity", "distribut", "incidence", "welfare"],
    "AI 与规则计算": ["large language model", "LLM", "agent", "symbolic", "logic program", "tax reasoning"],
}

# 经济学曲线/现象的识别词
PHENOMENA = {
    "拉弗曲线/弹性": ["laffer", "elasticity of taxable income", "bunching", "ETI", "marginal tax rate"],
    "遵从-稽查曲线": ["audit probability", "detection probability", "penalty rate", "Allingham", "compliance curve"],
    "政策采纳S曲线": ["take-up", "adoption", "diffusion", "s-curve", "salience"],
    "流动性约束": ["liquidity constraint", "financing constraint", "credit constraint", "cash"],
    "周期与演化": ["replicator", "cycle", "evolutionary game", "endogenous enforcement"],
    "损失厌恶/前景理论": ["loss aversion", "prospect theory", "reference point", "mental accounting"],
    "时间不一致/贴现": ["present bias", "discount", "time inconsistent", "hyperbolic"],
}

STOPWORDS = set("the a an and or of to in for on with by from as is are be that this we our it its at".split())


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def main():
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []
    meta_by_file = {x["local"]: x for x in log if x.get("local")}

    outputs = []
    for path in sorted(PDF_DIR.glob("*.pdf")):
        meta = meta_by_file.get(path.name, {})
        try:
            doc = pymupdf.open(path)
        except Exception as exc:
            print("打不开", path.name, exc)
            continue

        n_pages = doc.page_count
        head = clean("\n".join(doc[i].get_text() for i in range(min(3, n_pages))))
        full = clean("\n".join(p.get_text() for p in doc))
        # 常见页眉页脚噪声
        first = head[:2600]
        abstract_match = re.search(r"(?:Abstract|ABSTRACT)[:.\s]*(.{200,2200}?)(?:1\.?\s+Introduction|Introduction|JEL|Keywords|Keywords:)", head, re.I | re.S)
        abstract = clean(abstract_match.group(1)) if abstract_match else ""

        theme_hits = {}
        for theme, words in THEMES.items():
            n = sum(len(re.findall(re.escape(w), full, re.I)) for w in words)
            if n:
                theme_hits[theme] = n
        phen_hits = {}
        for name, words in PHENOMENA.items():
            n = sum(len(re.findall(re.escape(w), full, re.I)) for w in words)
            if n:
                phen_hits[name] = n

        # 候选公式：独占一行、含等号且不太长的文本
        eq_lines = []
        for line in full.split("."):
            s = line.strip()
            if 12 < len(s) < 150 and "=" in s and re.search(r"[A-Za-zα-ω∑∫∂]", s):
                if len(re.findall(r"[A-Za-z]", s)) > 3:
                    eq_lines.append(s)
            if len(eq_lines) >= 12:
                break

        # 年份检测：优先看题名页出现的 2026
        year = 2026 if re.search(r"\b2026\b", head[:1800]) else meta.get("year")

        rec = {
            "file": path.name,
            "bytes": path.stat().st_size,
            "pages": n_pages,
            "title": meta.get("title") or head[:180],
            "authors": meta.get("authors", []),
            "venue": meta.get("venue", ""),
            "year_detected": year,
            "doi": meta.get("doi", ""),
            "source": meta.get("source", ""),
            "landing": meta.get("landing", ""),
            "pdf_url": meta.get("pdf", ""),
            "cited_by": meta.get("cited"),
            "abstract": abstract,
            "first_text": first,
            "themes": theme_hits,
            "phenomena": phen_hits,
            "candidate_equations": eq_lines,
        }
        outputs.append(rec)
        print(f"{path.name[:38]:40s} {n_pages:>4}p  {sum(theme_hits.values()):>5} theme hits  {len(phen_hits)} phenomena")

    (ROOT / "analysis" / "extracted.json").write_text(
        json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\n已抽取", len(outputs), "篇 → papers/analysis/extracted.json")


if __name__ == "__main__":
    main()
