"""对本地语料批量计算 PCI，输出排名表与 JSON。

用法：python scripts/analyze_pci.py
结果：backend/data/pci_report.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.pci import analyze  # noqa: E402

CORPUS = ROOT / "backend" / "data" / "policies_corpus"
OUT = ROOT / "backend" / "data" / "pci_report.json"


def main() -> None:
    index = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    rows = []
    for item in index:
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        result = analyze(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "audience": item["audience"],
                "chars": item["chars"],
                "url": item["url"],
                **result.to_dict(),
            }
        )

    rows.sort(key=lambda r: r["score"], reverse=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{'PCI':>5}  {'等级':<5}{'面向':<4}{'字数':>7}  政策")
    print("-" * 78)
    for r in rows:
        print(f"{r['score']:5.1f}  {r['level']:<5}{r['audience']:<4}{r['chars']:7d}  {r['title'][:34]}")

    levels: dict[str, int] = {}
    for r in rows:
        levels[r["level"]] = levels.get(r["level"], 0) + 1
    print("\n分布:", " / ".join(f"{k} {v}" for k, v in levels.items()))
    print("结果已写入", OUT)


if __name__ == "__main__":
    main()
