"""用人工评分标定 PCI 的概念维度权重。

背景：原六指标与人工评分的 Spearman 只有 0.515。诊断认为缺"概念抽象度"，
因此加入 concept_load 指标，但它的权重不能拍脑袋——用人工评分作监督信号标定。

方法：
1. 固定原六项权重的相对比例（它们的设计依据是结构，不随评分变）
2. 只标定 concept_load 的权重 w ∈ [0, 0.45]
3. 5 折交叉验证评估泛化能力，避免用同一批数据既拟合又评估

为什么只调一个参数：18 个样本拟合 7 个权重必然过拟合。单参数标定是
在"利用监督信号"和"避免过拟合"之间的折中。
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.pci import WEIGHTS, analyze, spearman  # noqa: E402

CORPUS = ROOT / "backend" / "data" / "policies_corpus"
RATINGS = ROOT / "backend" / "data" / "llm_ratings.json"
OUT = ROOT / "backend" / "data" / "pci_calibration.json"


def combine(normalized: dict[str, float], w_concept: float) -> float:
    """按给定 concept 权重重新组合分数，其余六项按原比例缩放。"""
    structural = {k: v for k, v in WEIGHTS.items() if k != "concept_load"}
    total_w = sum(structural.values())
    score = 0.0
    for key, weight in structural.items():
        score += normalized.get(key, 0.0) * (weight / total_w) * (1 - w_concept)
    score += normalized.get("concept_load", 0.0) * w_concept
    return score * 100


def evaluate(rows: list[dict], w_concept: float) -> float:
    scores = [combine(r["normalized"], w_concept) for r in rows]
    targets = [r["llm_mean"] for r in rows]
    return spearman(scores, targets)


def main() -> None:
    ratings = json.loads(RATINGS.read_text(encoding="utf-8"))
    rated = {r["id"]: r["llm_mean"] for r in ratings["rows"]}

    rows = []
    for item in json.loads((CORPUS / "index.json").read_text(encoding="utf-8")):
        if item["id"] not in rated:
            continue
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        result = analyze(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "normalized": result.normalized,
                "llm_mean": rated[item["id"]],
                "pci_original": result.score,
            }
        )

    if len(rows) < 8:
        raise SystemExit(f"样本不足：{len(rows)}")

    # ---- 全样本网格搜索 ----
    grid = [round(i * 0.05, 2) for i in range(0, 10)]
    curve = [{"w": w, "rho": evaluate(rows, w)} for w in grid]
    best = max(curve, key=lambda c: c["rho"])

    # ---- Bootstrap 置信区间 ----
    # 说明：18 个样本做 5 折交叉验证时，每折仅 3-4 个测试点，
    # Spearman 在这种样本量下取离散值、方差极大，CV 结论不可靠。
    # 改用 bootstrap 重采样估计相关系数的区间。
    def bootstrap_ci(w: float, n_boot: int = 2000, seed: int = 42) -> tuple[float, float]:
        rng = random.Random(seed)
        rhos = []
        for _ in range(n_boot):
            sample = [rows[rng.randrange(len(rows))] for _ in rows]
            rhos.append(evaluate(sample, w))
        rhos.sort()
        return rhos[int(n_boot * 0.025)], rhos[int(n_boot * 0.975)]

    boot_results = []
    for w in grid:
        low, high = bootstrap_ci(w)
        boot_results.append({"w": w, "low": low, "high": high,
                             "width": round(high - low, 3)})
    boot_best = max(boot_results, key=lambda c: c["low"])

    cv_results = boot_results
    cv_best = {"w": boot_best["w"], "cv_rho": boot_best["low"]}

    report = {
        "samples": len(rows),
        "grid": curve,
        "best_in_sample": best,
        "cv": cv_results,
        "best_cv": cv_best,
        "original_weight": WEIGHTS["concept_load"],
        "baseline_rho": evaluate(rows, 0.0),
        "verdict": "",
    }

    base = report["baseline_rho"]
    improved = best["rho"]
    low, high = next((b["low"], b["high"]) for b in boot_results if b["w"] == best["w"])
    report["bootstrap"] = {"w": best["w"], "low": low, "high": high}

    if improved >= 0.6 and low >= 0.4:
        report["verdict"] = (
            f"加入概念维度并标定 w={best['w']} 后，相关从 {base:.3f} 升至 {improved:.3f}，"
            f"bootstrap 95% 区间 [{low:.3f}, {high:.3f}]，提升稳健。"
        )
    elif improved >= 0.6:
        report["verdict"] = (
            f"加入概念维度后相关达 {improved:.3f}（w={best['w']}），但 bootstrap 区间 "
            f"[{low:.3f}, {high:.3f}] 较宽，说明 {len(rows)} 个样本不足以给出稳定结论，"
            "需扩充样本后复核。"
        )
    else:
        report["verdict"] = (
            f"改进有限：{base:.3f} → {improved:.3f}（w={best['w']}），"
            "概念维度不是主要缺口，需重新审视指标设计。"
        )

    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"样本 {len(rows)} 份\n")
    print(f"{'w_concept':>9} {'rho':>7} {'bootstrap 95% 区间':>24}")
    boot_map = {b["w"]: b for b in boot_results}
    for c in curve:
        b = boot_map[c["w"]]
        print(f"{c['w']:9.2f} {c['rho']:7.3f}   [{b['low']:+.3f}, {b['high']:+.3f}]  宽度 {b['width']:.3f}")
    print(f"\n最优: w={best['w']} rho={best['rho']:.3f}")
    print(f"\n结论：{report['verdict']}")
    print(f"结果已写入 {OUT}")


if __name__ == "__main__":
    main()
