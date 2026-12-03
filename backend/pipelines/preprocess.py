"""数据预处理管道。

    corpus/*.txt  ──清洗──>  条款切分  ──要素抽取──>  structured/*.json
                                                      │
                                                      └──> quality_report.json

用法：
    cd backend && python -m pipelines.preprocess
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from pipelines.extract import extract

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "policies_corpus"
STRUCTURED = ROOT / "data" / "structured"
REPORT = ROOT / "data" / "quality_report.json"


def run() -> dict[str, Any]:
    index = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    STRUCTURED.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = []
    for item in index:
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue

        text = path.read_text(encoding="utf-8")
        result = extract(text)
        payload = {
            "id": item["id"],
            "title": item["title"],
            "audience": item["audience"],
            "url": item["url"],
            "source_chars": item["chars"],
            **result.to_dict(),
        }
        (STRUCTURED / f"{item['id']}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        records.append(
            {
                "id": item["id"],
                "title": item["title"],
                "audience": item["audience"],
                **result.stats,
            }
        )

    total = len(records)
    avg_completeness = sum(r["completeness"] for r in records) / max(1, total)
    clause_lengths = sorted(r["mean_clause_chars"] for r in records)
    median_clause = clause_lengths[len(clause_lengths) // 2] if clause_lengths else 0.0
    low_quality = [r for r in records if r["completeness"] < 0.75]

    def diagnose(r: dict[str, Any]) -> str:
        """区分三类低质量：抓取不全 / 文件本身无量化要素 / 抽取遗漏。"""
        if r["chars"] < 800:
            return "抓取不完整（正文过短）"
        if r.get("quant_signals", 0) == 0:
            return "纲领性或程序性文件，原文无量化要素"
        return "原文含量化要素但抽取不全，需补充规则"

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "documents": total,
        "avg_completeness": round(avg_completeness, 3),
        "median_clause_chars": round(median_clause, 1),
        "low_quality": [
            {"id": r["id"], "title": r["title"], "chars": r["chars"],
             "completeness": r["completeness"], "diagnosis": diagnose(r),
             "missing": [k for k in ("doc_no", "amount", "ratio", "period") if r["counts"].get(k, 0) == 0]}
            for r in low_quality
        ],
        "totals": {
            kind: sum(r["counts"].get(kind, 0) for r in records)
            for kind in ("doc_no", "effective", "deadline", "amount", "ratio", "period", "subject", "industry")
        },
        "per_document": sorted(records, key=lambda r: r["completeness"], reverse=True),
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'完整度':>6} {'条款':>4} {'要素':>5} {'字数':>7}  政策")
    print("-" * 76)
    for r in report["per_document"]:
        print(f"{r['completeness']:6.2f} {r['clauses']:4d} {r['elements']:5d} {r['chars']:7d}  {r['title'][:32]}")
    print("\n汇总：")
    print(f"  文档 {total} 份，平均要素完整度 {avg_completeness:.1%}，条款长度中位数 {median_clause:.0f} 字")
    print(f"  要素总数：" + " / ".join(f"{k} {v}" for k, v in report["totals"].items()))
    if low_quality:
        print(f"  低质量文档 {len(low_quality)} 份：")
        for r in report["low_quality"]:
            print(f"    - {r['title'][:26]}：{r['diagnosis']}")
    print(f"\n结构化结果 -> {STRUCTURED}")
    print(f"质量报告   -> {REPORT}")
    return report


if __name__ == "__main__":
    run()
