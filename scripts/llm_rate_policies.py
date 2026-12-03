"""用 5 个独立"评分者"给政策打难度分，检验 PCI 的效度。

方法说明（写进文档时要交代清楚）：
- 5 个评分者是 5 个不同专业视角的 LLM 实例（税务师、企业会计、税务干部、
  法学研究者、小微企业主），各自独立打分，互不可见。
- 采用 LLM-as-annotator 范式：先用明确 rubric 约束输出，再报告评分者间一致性。
  若一致性低，说明"难度"本身主观，PCI 就不该追求与它高度相关。
- 打分对象是每份政策的前 1800 字 + 元信息（条款数、字数、文号数）。
  给全文会超出必要长度，给摘要又不足以判断结构。

用法：
    python scripts/llm_rate_policies.py            # 全量
    python scripts/llm_rate_policies.py --limit 3  # 先试 3 份
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402
from openai import OpenAI  # noqa: E402

from engine.pci import analyze, spearman  # noqa: E402

load_dotenv(ROOT / "backend" / ".env")

CORPUS = ROOT / "backend" / "data" / "policies_corpus"
OUT = ROOT / "backend" / "data" / "llm_ratings.json"

PERSONAS = [
    ("税务师", "在一线为中小企业做税务合规，熟悉政策文本但时间被客户切碎，只关心能不能快速判断适用条件。"),
    ("企业会计", "非税务专业出身，日常做账报税，遇到政策文件需要逐条对照自己公司情况。"),
    ("基层税务干部", "熟悉征管流程，但要从纳税人视角判断一份文件好不好懂、好不好办。"),
    ("法学研究者", "关注条文结构、例外条款与跨文件引用，对表述严谨性敏感。"),
    ("小微企业主", "没有财税背景，只想知道这份文件跟自己有没有关系、要做什么。"),
]

RUBRIC = """评分标准（1-10 分，只评"理解并执行"的难度，不评重要性）：
1-2：结构清晰，条件少，读完就知道要做什么
3-4：有几个条件，需要对照自己的情况判断
5-6：条件与例外交织，需要一定专业背景才能判断适用性
7-8：跨多份文件引用，分档与例外多，非专业者容易误判
9-10：结构复杂且存在多处例外/交叉引用，即便专业人员也需反复核对

输出格式（严格两行）：
SCORE: <整数>
REASON: <不超过 40 字>"""


def build_prompt(title: str, text: str, meta: dict, role: str, background: str) -> str:
    head = text[:1800]
    return f"""你是一位{role}。{background}

下面是《{title}》的开头部分。请判断"理解并执行这份文件"对你而言的难度。

元信息：全文 {meta['chars']} 字，约 {meta['sentences']} 个长句，含 {meta['doc_refs']} 处文号引用、{meta['numbers']} 处数值阈值。

{RUBRIC}

正文：
{head}
"""


def parse_score(text: str) -> tuple[int, str]:
    m = re.search(r"SCORE\s*[:：]\s*(\d+)", text)
    if not m:
        return 0, ""  # 解析失败就返回 0，不伪装成有效分
    score = max(1, min(10, int(m.group(1))))
    r = re.search(r"REASON\s*[:：]\s*(.+)", text)
    reason = r.group(1).strip()[:60] if r else ""
    return score, reason


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    api_key = os.getenv("DEEPSEEK_API_KEY", "")
    if not api_key:
        raise SystemExit("缺少 DEEPSEEK_API_KEY")

    client = OpenAI(api_key=api_key, base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"))
    model = os.getenv("TAX_AGENT_MODEL", "deepseek-flash")

    index = json.loads((CORPUS / "index.json").read_text(encoding="utf-8"))
    if args.limit:
        index = index[: args.limit]

    results = []
    for item in index:
        path = CORPUS / f"{item['id']}.txt"
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        pci_result = analyze(text)

        ratings = []
        for role, background in PERSONAS:
            prompt = build_prompt(item["title"], text, pci_result.stats, role, background)
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=1200,
                    extra_body={"reasoning_effort": "low"},
                )
                content = resp.choices[0].message.content or ""
                score, reason = parse_score(content)
            except Exception as exc:  # noqa: BLE001
                score, reason = 0, f"调用失败：{exc}"
            ratings.append({"role": role, "score": score, "reason": reason})
            time.sleep(0.4)

        valid = [r["score"] for r in ratings if r["score"] > 0]
        mean_score = round(sum(valid) / len(valid), 2) if valid else 0.0
        results.append(
            {
                "id": item["id"],
                "title": item["title"],
                "pci": round(pci_result.score, 1),
                "llm_mean": mean_score,
                "llm_ratings": ratings,
                "llm_spread": max(valid) - min(valid) if valid else 0,
            }
        )
        print(f"{item['title'][:28]:<30} PCI {pci_result.score:5.1f} | LLM {mean_score:4.1f} | 极差 {max(valid)-min(valid) if valid else 0}")

    # 一致性：评分者两两 Spearman 的平均
    pairwise = []
    for i in range(len(PERSONAS)):
        for j in range(i + 1, len(PERSONAS)):
            a = [r["llm_ratings"][i]["score"] for r in results]
            b = [r["llm_ratings"][j]["score"] for r in results]
            pairwise.append(spearman(a, b))
    agreement = round(sum(pairwise) / len(pairwise), 3) if pairwise else 0.0

    pci_scores = [r["pci"] for r in results]
    llm_means = [r["llm_mean"] for r in results]
    rho = spearman(pci_scores, llm_means)

    summary = {
        "rated_documents": len(results),
        "persons": [p[0] for p in PERSONAS],
        "model": model,
        "inter_rater_agreement": agreement,
        "spearman_pci_vs_llm": rho,
        "spread_mean": round(sum(r["llm_spread"] for r in results) / max(1, len(results)), 2),
        "verdict": "",
        "rows": sorted(results, key=lambda r: -r["pci"]),
    }
    if agreement < 0.4:
        summary["verdict"] = (
            "评分者一致性过低（<0.4），说明「难度」高度依赖视角，"
            "PCI 不应追求与其高度相关，应改为分角色报告。"
        )
    elif rho >= 0.6:
        summary["verdict"] = "PCI 与独立评分的秩相关达到 0.6 以上，效度获得初步支持。"
    elif rho >= 0.4:
        summary["verdict"] = "中等相关，方向一致但精度不足，需调整权重或指标。"
    else:
        summary["verdict"] = "相关不足（<0.4），指标选择可能偏离「理解难度」，需要重构。"

    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n评分者间一致性（两两 Spearman 均值）:", agreement)
    print("PCI 与 LLM 平均分的 Spearman:", rho)
    print("结论:", summary["verdict"])
    print("结果已写入", OUT)


if __name__ == "__main__":
    main()
