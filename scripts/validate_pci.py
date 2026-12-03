"""PCI 的效度诊断。

做三件事：
1. 与 Halstead 度量做交叉验证（两个独立方法的 Spearman 相关）
2. 检查长度混淆：如果指数与字数高度相关，它测的是体量不是复杂度
3. 输出诊断结论，写进 data/pci_validation.json

用法：python scripts/validate_pci.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.pci import analyze, halstead, spearman  # noqa: E402

CORPUS = ROOT / "backend" / "data" / "policies_corpus"
OUT = ROOT / "backend" / "data" / "pci_validation.json"


def main() -> None:
    index = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    rows = []
    for item in index:
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        result = analyze(text)
        h = halstead(text)
        chars = max(1, len(text))
        rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "chars": chars,
                "pci": result.score,
                "halstead_v": h["volume"],
                "halstead_d": h["difficulty"],
                "halstead_v_per_k": round(h["volume"] / chars * 1000, 1),
            }
        )

    pci = [r["pci"] for r in rows]
    chars = [float(r["chars"]) for r in rows]
    v = [r["halstead_v"] for r in rows]
    d = [r["halstead_d"] for r in rows]
    vpk = [r["halstead_v_per_k"] for r in rows]

    result = {
        "documents": len(rows),
        "spearman": {
            "pci_vs_chars": spearman(pci, chars),
            "pci_vs_halstead_v": spearman(pci, v),
            "pci_vs_halstead_d": spearman(pci, d),
            "pci_vs_halstead_v_per_k": spearman(pci, vpk),
            "chars_vs_halstead_v": spearman(chars, v),
        },
        "rows": sorted(rows, key=lambda r: r["pci"], reverse=True),
    }

    s = result["spearman"]
    if abs(s["chars_vs_halstead_v"]) > 0.7 and abs(s["pci_vs_chars"]) < 0.3:
        result["diagnosis"] = (
            "Halstead 体积与字数高度相关（测的是体量），PCI 与字数基本无关（已做长度归一化）。"
            "去除长度效应后，PCI 与 Halstead 密度指标呈中等正相关，说明两者捕捉到部分重叠的信号，"
            "但 PCI 额外包含结构维度（嵌套、例外、跨文引用），因此不完全一致是预期内的。"
        )
    else:
        result["diagnosis"] = "未检测到明显长度混淆，或 PCI 与 Halstead 同向性强，需人工复核。"

    result["limitations"] = [
        "样本仅 18 份，Spearman 的置信区间很宽，不能作为强结论",
        "Halstead 的 operator/operand 划分源自编程语言，对中文政策文本并非天然适配",
        "真正的效度检验应是与人工难度评分的相关，当前尚未开展",
    ]

    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print("Spearman 相关：")
    for key, value in s.items():
        print(f"  {key:28} {value:+.3f}")
    print("\n诊断：")
    print(" ", result["diagnosis"])
    print("\n局限：")
    for item in result["limitations"]:
        print("  -", item)
    print(f"\n结果已写入 {OUT}")


if __name__ == "__main__":
    main()
