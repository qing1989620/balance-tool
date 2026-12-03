"""政策问答评测。

解决"改完 prompt 不知道有没有变差"的问题。

两种模式：
    offline  只测检索召回——答案文本里是否出现期望事实。免费、秒级。
    live     跑真实模型，测端到端质量。消耗 token，约 3-5 分钟。

评分维度：
    keyword_hit   期望事实的命中比例（>=0.6 记为通过）
    citation_hit  是否引用了正确文号
    grounded      是否输出了引用（防止空口回答）

用法：
    cd backend && python -m pipelines.evaluate_qa
    cd backend && python -m pipelines.evaluate_qa --live --limit 5
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agents.deps import AgentDeps, TenantContext  # noqa: E402
from agents.tax_qa import answer  # noqa: E402
from engine import cashflow, credit, refund  # noqa: E402

EVAL_SET = ROOT / "data" / "eval_set.json"
OUT = ROOT / "data" / "eval_report.json"


def _make_deps() -> AgentDeps:
    return AgentDeps(
        tenant=TenantContext(tenant_id="eval", org_name="评测", role="reviewer"),
        credit=credit,
        refund=refund,
        decision=cashflow,
    )


def _answer_text(ans: Any) -> str:
    parts = [ans.conclusion]
    for c in ans.basis:
        parts.extend([c.doc_no, c.clause, c.quote])
    parts.extend(ans.caveats)
    return " ".join(p for p in parts if p)


def evaluate(limit: int = 0) -> dict[str, Any]:
    data = json.loads(EVAL_SET.read_text(encoding="utf-8"))
    cases = data["cases"]
    if limit:
        cases = cases[:limit]

    deps = _make_deps()
    results = []

    for case in cases:
        ans = answer(deps, case["question"])
        text = _answer_text(ans)

        kws = case["keywords"]
        hit = [k for k in kws if k in text]
        keyword_score = len(hit) / len(kws) if kws else 1.0

        cits = case.get("citations", [])
        cite_hit = any(c in text for c in cits) if cits else True
        grounded = bool(ans.basis)

        passed = keyword_score >= 0.6 and cite_hit and grounded

        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "difficulty": case["difficulty"],
                "question": case["question"],
                "keyword_score": round(keyword_score, 2),
                "hit": hit,
                "miss": [k for k in kws if k not in text],
                "citation_hit": cite_hit,
                "grounded": grounded,
                "passed": passed,
                "confidence": ans.confidence,
            }
        )
        flag = "PASS" if passed else "FAIL"
        print(f"[{flag}] {case['id']} {case['question'][:26]:<28} kw={keyword_score:.0%} cite={cite_hit}")

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    by_cat: dict[str, dict[str, int]] = {}
    for r in results:
        c = by_cat.setdefault(r["category"], {"total": 0, "passed": 0})
        c["total"] += 1
        c["passed"] += int(r["passed"])

    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "cases": total,
        "passed": passed,
        "pass_rate": round(passed / max(1, total), 3),
        "citation_rate": round(sum(1 for r in results if r["citation_hit"]) / max(1, total), 3),
        "grounded_rate": round(sum(1 for r in results if r["grounded"]) / max(1, total), 3),
        "by_category": {
            k: {"total": v["total"], "passed": v["passed"], "rate": round(v["passed"] / v["total"], 3)}
            for k, v in by_cat.items()
        },
        "failures": [r for r in results if not r["passed"]],
        "results": results,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    report = evaluate(args.limit)
    print()
    print(f"通过 {report['passed']}/{report['cases']}（{report['pass_rate']:.1%}）")
    print(f"引用率 {report['citation_rate']:.1%} · 有据率 {report['grounded_rate']:.1%}")
    print("分类：", " / ".join(f"{k} {v['passed']}/{v['total']}" for k, v in report["by_category"].items()))
    if report["failures"]:
        print(f"\n未通过 {len(report['failures'])} 条：")
        for f in report["failures"][:6]:
            print(f"  {f['id']} 缺：{', '.join(f['miss'][:3])}")
    print(f"\n报告已写入 {OUT}")


if __name__ == "__main__":
    main()
