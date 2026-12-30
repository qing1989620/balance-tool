"""Run only local host handlers. A failed or unknown condition blocks descendants."""

from decimal import Decimal

from engine import credit
from engine import fiscal_case as calc
from engine.rules import load_rule_set

from .facts import FIELDS, required, validate
from .plan import plan

REF = "https://fgk.chinatax.gov.cn/zcfgk/c102416/c5242450/content.html"
FILING = "https://zhejiang.chinatax.gov.cn/art/2025/8/25/art_8409_84271.html"


class Stop(Exception):
    pass


def check(condition, detail):
    if not condition:
        raise Stop(detail)


def run_case(q, route, data, confirmed=False, *, selector=True):
    flow = plan(q, route, selector=selector)
    keys = required(route, data)
    data = {k: v for k, v in data.items() if k in keys and v != ""}
    v, missing, errors = validate(route, data)
    flow.update(
        fields=keys,
        values=data,
        missing=missing,
        errors=errors,
        versions=[],
        status="pending",
    )
    result = {
        "workflow": flow,
        "basis": [],
        "confidence": "low",
        "needs_human_review": True,
        "caveats": [],
        "conclusion": "",
    }
    lines = []
    rules = {}
    checks = {}
    stage = {}

    def policy():
        for name in ("credit", "refund"):
            if (name == "credit" and route == "refund") or (
                name == "refund" and route in {"credit", "repair"}
            ):
                continue
            rule = rules[name] = load_rule_set(name)
            meta = rule.raw["meta"]
            flow["versions"].append(
                {
                    "name": name,
                    "version": rule.version,
                    "checksum": rule.checksum,
                    "effective": meta["effective_from"],
                    "url": REF if name == "refund" else meta["source_url"],
                }
            )
            result["basis"].append(
                {
                    "doc_no": meta["source"],
                    "clause": "第一至七条、九条及征管公告第三条"
                    if name == "refund"
                    else "评价指标与修复规则（简化模拟）",
                    "quote": "",
                }
            )
        if "refund" in rules:
            flow["versions"][-1]["filing"] = FILING
        return "已定位适用规则包，未将新闻作为计算依据"

    def version():
        if "day" not in v:
            return None
        check(
            all(r.active_on(v["day"]) for r in rules.values()),
            "此日期不在已建模版本的生效区间，请核对申请日。",
        )
        if "credit" in rules:
            check(
                rules["credit"].checksum == credit._RULE_SET.checksum,
                "信用规则与运行引擎版本不一致，请刷新规则。",
            )
        return str(v["day"])

    def facts():
        if missing or errors or not confirmed:
            return None
        return "已确认本次输入"

    def score():
        stage["p"] = calc.profile(v)
        s = stage["score"] = credit.evaluate(stage["p"])
        lines.append(
            f"信用模拟为 {s.final_score:g} 分（{s.grade.value} 级），起评 {s.start_score:g} 分，扣减 {s.total_deduction:g} 分。"
        )
        result["caveats"].append(
            "按平台六项扣分和简化评级模型模拟，未覆盖全部评价指标。实际级别以税务机关结果为准。"
        )
        return f"{s.start_score:g} − {s.total_deduction:g}，按规则限分和判级"

    def repair():
        r = stage["repair"] = credit.repair_preview(
            stage["p"], [v["repair_id"]], v["days"]
        )
        lines.append(
            f"若该项符合修复条件，模拟恢复 {r['restored_points']:g} 分，修复后 {r['after_score']:g} 分。"
        )
        return f"{r['affected_points']:g} 分 × {r['ratio']:.0%}"

    def grade():
        return "用户确认级别 " + v["grade"]

    def window():
        reasons = stage["blocked"] = calc.eligibility(v, rules["refund"], v["grade"])
        if v["prefer"] == "是":
            raise Stop("涉及优惠切换及缴回例外，须先人工核实，已暂停金额测算。")
        if reasons:
            lines.append("当前场景未满足的条件包括" + "、".join(reasons) + "。")
            if v["industry"] == "房地产开发经营业":
                result["caveats"].append(
                    "本次仅测房地产专门口径，其他可选口径须另行核实。"
                )
        return "存在未通过条件" if reasons else "已核对本模型的资格条件"

    def tier():
        band, base = calc.tier(v, rules["refund"])
        return f"{band['name']}，计算基数 {base:,.2f} 元"

    def amount():
        result["caveats"].append(
            "按已确认行业和期间模拟，出口业务、优惠切换及特殊情形另行核实。金额以主管税务机关核定为准。"
        )
        if stage["blocked"]:
            return "当前申请未通过条件，不报出金额"
        value, formula = calc.compute(v, rules["refund"])
        stage["amount"] = value
        lines.append(f"按已确认条件，模拟可退 {value:,.2f} 元。")
        return formula

    def paths():
        rows = stage["paths"] = calc.compare(
            v, rules["refund"], stage["p"], stage["repair"]
        )
        result["caveats"].append(
            "情景比较固定基期、余额、比例及其他资格条件。后两条假设修复生效，等待情景另假设守信加 1 分。跨期须重新核实。"
        )
        if stage["score"].grade.value != v["grade"]:
            result["caveats"].append(
                "模拟等级与填报等级不同。当前路径采用填报等级，修复路径仅作情景演算。"
            )
        for x in rows:
            lines.append(
                x["name"]
                + f"（{x['grade']} 级）"
                + (
                    "未通过条件，" + "、".join(x["blocked"])
                    if x["blocked"]
                    else f"净现金流 {x['net']:,.2f} 元，退税 {x['refund']:,.2f} 元，支出 {x['cost']:,.2f} 元。"
                )
            )
        return "仅在满足条件的路径中计算退税减支出"

    def audit():
        if "score" in stage:
            s = stage["score"]
            items = rules["credit"].raw["deduction_items"]
            expected = {"S1": 100, "S2": 93, "S3": 90}[v["start"]] - sum(
                v[i["id"]] * i["deduct"] for i in items
            )
            check(
                s.final_score == round(min(100, max(expected, 0)), 2),
                "信用评分复算不一致",
            )
            if "repair" in stage:
                r = stage["repair"]
                check(
                    abs(
                        r["after_score"]
                        - min(100, max(0, expected + r["restored_points"]))
                    )
                    < 0.011,
                    "修复后分数复算不一致",
                )
        if "amount" in stage:
            check(calc.reference(v) == stage["amount"], "金额复算不一致")
        for x in stage.get("paths", []):
            if x["refund"] is not None:
                check(
                    x["refund"] == calc.reference(v)
                    and x["net"] + x["cost"] == x["refund"],
                    "路径金额复算不一致",
                )
        if "paths" in stage:
            flow["paths"] = [
                {k: str(t) if isinstance(t, Decimal) else t for k, t in x.items()}
                for x in stage["paths"]
            ]
        return (
            "金额按分复算通过"
            if "amount" in stage
            else ("评分核对通过" if "score" in stage else "资格阻断，未输出金额")
        )

    handlers = {
        "policy": policy,
        "version": version,
        "facts": facts,
        "credit": score,
        "repair": repair,
        "grade": grade,
        "window": window,
        "tier": tier,
        "amount": amount,
        "paths": paths,
        "audit": audit,
    }
    for step in flow["steps"]:
        k = step["id"]
        if not all(checks.get(d) == "pass" for d in step["after"]):
            continue
        try:
            check(not flow["uncovered"], "任务所需能力未找全，请补充具体问题。")
            detail = handlers[k]()
            step.update(
                state="pass" if detail else "unknown", detail=detail or "等待补充或确认"
            )
        except (Stop, ArithmeticError, KeyError, ValueError) as exc:
            step.update(
                state="fail",
                detail=str(exc)
                if isinstance(exc, Stop)
                else "规则或输入不一致，请复核。",
            )
            flow["status"] = "blocked"
            result["conclusion"] = step["detail"]
            for s in flow["steps"]:
                if s["id"] not in {"policy", "version", "facts"} and s is not step:
                    s.pop("detail", None)
            return result
        checks[k] = step["state"]
    if checks.get("audit") == "pass":
        flow["status"] = (
            "verified" if not stage.get("blocked") or "paths" in stage else "ineligible"
        )
        result.update(conclusion="\n\n".join(lines), confidence="medium")
    else:
        labels = "、".join(FIELDS[k]["label"] for k in missing[:3])
        result["conclusion"] = "；".join(errors) or (
            f"请先补充{labels}。下方可核对其余资料，确认后再测算。"
            if missing
            else "资料已填齐。请检查申请日期、单位与字段来源，确认后再测算。"
        )
    return result
