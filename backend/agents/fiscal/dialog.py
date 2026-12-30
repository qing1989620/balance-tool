"""Only trusted local values can produce numeric results. Never send case forms to a model."""

import re

from agents import tax_qa, tools

from .execute import run_case
from .facts import extract
from .plan import intent, plan


def quote_key(s):
    return re.sub(r"[\s，,。；;：:、《》“”]", "", s)


def explain(deps, q, history, references):
    context = q
    if history and re.search(
        "^(那|它|这|还|为什么|具体|怎么|有没|如果|举例|详细|继续|第)", q
    ):
        context = (
            "此前政策问题（仅供理解指代）\n"
            + "\n".join(history[-3:])
            + "\n本轮问题\n"
            + q
        )
    answer, usage = tax_qa.answer_with_usage(deps, context, references=references)
    body = answer.model_dump(mode="json")
    hits = tools.tool_search_policy(deps, context)
    flow = plan(q, "policy")
    body["workflow"] = flow
    flow["steps"][0].update(
        state="pass" if hits else "unknown", detail=f"本地规则库命中 {len(hits)} 组"
    )
    approved = []
    for item in body["basis"]:
        doc, quote = map(quote_key, (item["doc_no"], item["quote"]))
        for h in hits:
            excerpts = h["excerpts"]
            if len(doc) < 5 or doc not in quote_key(h["source"]) or len(quote) < 5:
                continue
            match = next((e for e in excerpts if quote in quote_key(e["text"])), None)
            if match:
                approved.append(
                    {
                        "doc_no": h["source"],
                        "clause": match["clause"],
                        "quote": match["text"][:240],
                    }
                )
                break
    verified = bool(approved) and len(approved) == len(body["basis"])
    flow.update(status="quoted" if verified else "review")
    flow["steps"][-1].update(
        state="pass" if verified else "unknown",
        detail="引文与本地规则片段匹配，不代表全文核准"
        if verified
        else "未完全匹配，以下为本地检索片段",
    )
    if not verified:
        body["confidence"] = "low"
        body["needs_human_review"] = True
        body["basis"] = [
            {"doc_no": h["source"], "clause": e["clause"], "quote": e["text"][:200]}
            for h in hits
            for e in h["excerpts"][:2]
        ]
        body["caveats"].insert(
            0, "模型引文未经逐条确认。下列片段来自本地规则摘要，请对照原文。"
        )
    else:
        body["basis"] = approved
    if not hits or (
        usage.get("status") == "success"
        and re.search(
            r"(?:你|贵司|该企业|预计|测算|应退|可退|可抵|应缴).{0,24}\d[\d,.]*\s*[亿万]?元",
            body["conclusion"],
        )
    ):
        body["conclusion"] = (
            "缺少足以给出企业结论的证据。如需估算金额，请选择下方测算模式并核对资料。"
        )
        body.update(confidence="low", needs_human_review=True)
    return body, usage


def respond(deps, req, previous, history, references):
    q = req.question
    if re.search("换一?家|另一家|换企业|重新开始|清空", q):
        previous = {}
        history = []
    route = req.mode if req.mode != "auto" else intent(q, previous.get("route"))
    if route == "policy":
        body, usage = explain(deps, q, history, references)
        suggested = body.pop("calculation", None)
        if (
            req.mode == "auto"
            and suggested
            and usage.get("status") == "success"
            and not re.search(
                "只(看|查|解释|讲|问)|不用|不要|不算|个税|个人所得税|出口退税", q
            )
        ):
            # A model may open a blank draft, never confirm or supply facts.
            return run_case(q, suggested, extract(q), False), usage
        return body, usage
    if req.facts is not None:
        data = req.facts
    else:
        data = (
            dict(previous.get("values", {})) if previous.get("route") == route else {}
        )
        fresh = extract(q)
        if "industry" in fresh and data.get("industry") != fresh["industry"]:
            for k in ("base", "window", "ratio"):
                data.pop(k, None)
        data.update(fresh)
    return run_case(
        q, route, data, req.confirm and req.mode == route and req.facts is not None
    ), {}
