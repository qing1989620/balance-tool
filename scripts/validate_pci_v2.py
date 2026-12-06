"""生成 PCI v2 报告：BT 分数、bootstrap CI、特征相关。

用法：python scripts/validate_pci_v2.py
输出：backend/data/pci_v2.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.pci_v2 import build  # noqa: E402

OUT = ROOT / "backend" / "data" / "pci_v2.json"


def main() -> None:
    result = build()
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"文档 {result['documents']}，评分者 {result['persons']}，bootstrap {result['bootstrap']}")
    print("相关：")
    for key, value in result["correlations"].items():
        print(f"  {key:28} {value:+.3f}")
    print("\nTop 5（BT 分数）：")
    for row in result["rows"][:5]:
        print(f"  {row['bt_score']:5.1f}  [{row['ci_low']:.1f}, {row['ci_high']:.1f}]  {row['title'][:38]}")
    print(f"\n结果已写入 {OUT}")


if __name__ == "__main__":
    main()
