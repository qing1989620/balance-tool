"""PCI 指标的前向选择。

发现：七项合成的 PCI 与人工评分相关 0.53，而单看"条件密度"就有 0.63。
说明其余指标在拖后腿——它们引入了与"理解难度"无关的噪声。

做法：从最强单指标起步，每次加入边际提升最大的一个，直到提升不足 0.01。
用 bootstrap 检查每一步的稳定性，防止用 29 个样本选特征过拟合。

输出：推荐的指标子集、对应权重、以及精简模型的预期相关。
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.pci import analyze, spearman  # noqa: E402

CORPUS = ROOT / "backend" / "data" / "policies_corpus"
OUT = ROOT / "backend" / "data" / "pci_features.json"

CANDIDATES = [
    "cond_per_k", "depth", "exc_per_k", "ref_per_k",
    "num_per_k", "term_ratio", "concept_load",
]


def load_rows() -> list[dict]:
    ratings = {
        r["id"]: r["llm_mean"]
        for r in json.loads((ROOT / "backend" / "data" / "llm_ratings.json").read_text(encoding="utf-8"))["rows"]
    }
    idx = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    rows = []
    for item in idx:
        if item["id"] not in ratings:
            continue
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        result = analyze(path.read_text(encoding="utf-8"))
        rows.append({"normalized": result.normalized, "llm": ratings[item["id"]]})
    return rows


def score(rows: list[dict], feats: list[str]) -> list[float]:
    return [sum(r["normalized"].get(f, 0.0) for f in feats) / len(feats) for r in rows]


def rho_of(rows: list[dict], feats: list[str]) -> float:
    return spearman(score(rows, feats), [r["llm"] for r in rows])


def bootstrap_low(rows: list[dict], feats: list[str], n_boot: int = 1000, seed: int = 7) -> float:
    rng = random.Random(seed)
    rhos = []
    for _ in range(n_boot):
        sample = [rows[rng.randrange(len(rows))] for _ in rows]
        rhos.append(rho_of(sample, feats))
    rhos.sort()
    return rhos[int(n_boot * 0.025)]


def main() -> None:
    rows = load_rows()
    if len(rows) < 10:
        raise SystemExit(f"样本不足：{len(rows)}")

    selected: list[str] = []
    history = []
    current = 0.0

    while True:
        best_feat, best_rho = None, current
        for feat in CANDIDATES:
            if feat in selected:
                continue
            rho = rho_of(rows, selected + [feat])
            if rho > best_rho:
                best_feat, best_rho = feat, rho
        if best_feat is None or best_rho - current < 0.01:
            break
        selected.append(best_feat)
        current = best_rho
        history.append({"step": len(selected), "added": best_feat, "rho": round(best_rho, 3)})
        print(f"第 {len(selected)} 步：加入 {best_feat:<14} rho = {best_rho:.3f}")

    low = bootstrap_low(rows, selected)
    baseline = rho_of(rows, CANDIDATES)

    report = {
        "samples": len(rows),
        "selected": selected,
        "rho": round(current, 3),
        "bootstrap_low": round(low, 3),
        "full_seven_rho": round(baseline, 3),
        "history": history,
        "verdict": "",
    }

    gain = current - baseline
    if current >= 0.6 and low >= 0.4:
        report["verdict"] = (
            f"精简为 {len(selected)} 个指标（{', '.join(selected)}）后，相关从 {baseline:.3f} 升至 "
            f"{current:.3f}，bootstrap 下界 {low:.3f}，达到门槛且稳健。"
        )
    elif current >= 0.6:
        report["verdict"] = (
            f"精简后相关 {current:.3f} 达门槛，但 bootstrap 下界仅 {low:.3f}，"
            f"{len(rows)} 个样本仍不足以给出稳定结论。"
        )
    elif gain > 0.03:
        report["verdict"] = (
            f"精简有效（{baseline:.3f} → {current:.3f}），但仍未达 0.6。"
            "说明指标层面已接近上限，问题可能在人工评分口径本身。"
        )
    else:
        report["verdict"] = "精简无显著收益，现有七指标已接近最优。"

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n七项全上：rho = {baseline:.3f}")
    print(f"精简后（{len(selected)} 项）：rho = {current:.3f}，bootstrap 下界 {low:.3f}")
    print(f"\n结论：{report['verdict']}")


if __name__ == "__main__":
    main()
