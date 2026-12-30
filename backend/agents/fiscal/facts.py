"""No enterprise defaults cross the conversational boundary. Suggestions require review."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from engine import credit, ocr_parse
from engine.models import Industry

YES = ["是", "否"]
GRADES = list("ABMCD")
TIERS = [i.value for i in Industry]
DEDUCTIONS = credit.indicators()["items"]
FIELDS = {}


def field(key, title, options=None, ceiling=10**12, *, unit="", whole=False):
    FIELDS[key] = {
        "key": key,
        "label": title,
        "options": options or [],
        "max": ceiling,
        "unit": unit,
        "whole": whole,
    }


field("day", "申请或模拟基准日")
field("industry", "按公告第3、4条核实的行业", TIERS)
field("grade", "提交申请时的信用级别", GRADES)
field("general", "增值税一般纳税人", YES)
field("fraud", "前36个月有骗税或虚开记录", YES)
field("penalties", "前36个月因偷税受处罚次数", ceiling=999, whole=True)
field("prefer", "2019年4月起享受过即征即退或先征后返（退）", YES)
field("balance", "当期期末留抵税额", unit="元")
field("base", "基期期末留抵税额", unit="元")
field("window", "满足连续期间要求且期间未重复使用", YES)
field("ratio", "进项构成比例", ceiling=100, unit="%")
field("start", "起评档次", ["S1", "S2", "S3"])
field("years", "实际生产经营年限", ceiling=200, unit="年")
field("prior", "上年度等级", GRADES + ["无"])
field("direct", "有直接判 D 情形", YES)
field("accounts", "账簿可准确核算", YES)
field("months", "零申报月数", ceiling=12, unit="月", whole=True)
field("reason", "零申报原因", ["留抵", "加计抵减", "季节性", "政策性减免", "非正常"])
for item in DEDUCTIONS:
    field(
        item["id"],
        item["name"],
        ceiling=12 if item["unit"] == "月" else 999,
        unit=item["unit"],
        whole=True,
    )
field("repair_id", "本次拟修复事项", [r["id"] for r in DEDUCTIONS])
field("days", "至纠正时经过天数", ceiling=10000, unit="天", whole=True)
field("cost", "该事项修复支出", unit="元")
field("later", "等待期额外资金成本", unit="元")


def required(route, values):
    keys = ["day"]
    if route in {"refund", "paths"}:
        keys += [
            "industry",
            "grade",
            "general",
            "fraud",
            "penalties",
            "prefer",
            "balance",
            "ratio",
        ]
        if values.get("industry") in TIERS[-2:]:
            keys += ["base", "window"]
    if route in {"credit", "repair", "paths"}:
        keys += ["start", "years", "prior", "direct", "accounts", "months"]
        if values.get("months") not in ("0", 0):
            keys.append("reason")
        keys.extend(i["id"] for i in DEDUCTIONS)
    if route in {"repair", "paths"}:
        keys += ["repair_id", "days"]
    if route == "paths":
        keys += ["cost", "later"]
    return keys


def extract(q):
    out = {}
    try:
        fields = ocr_parse.parse(q)["fields"]
    except (ArithmeticError, ValueError):
        fields = []
    for f in fields:
        key = {
            "excess_input_credit": "balance",
            "established_years": "years",
            "tax_penalty_times": "penalties",
            "input_ratio": "ratio",
            "social_insurance_arrears": "cost",
        }.get(f["field"])
        if key:
            out[key] = str(round(f["value"] * 100, 6) if key == "ratio" else f["value"])
    if "一般纳税人" in q:
        if re.search("不是一般纳税人|非一般纳税人", q):
            out["general"] = "否"
        elif re.search("(我是|是|属于)一般纳税人", q):
            out["general"] = "是"
    for ind in TIERS[:-1]:
        if ind in q:
            out["industry"] = ind
    for k, rx in {
        "day": r"(\d{4}-\d\d-\d\d)",
        "grade": r"([ABMCD])\s*级",
        "ratio": r"(?:进项(?:构成)?比例|比例)[^\d\n]{0,6}(\d+(?:\.\d+)?)\s*[%％]",
        "years": r"经营\s*(\d+)\s*年",
    }.items():
        match = re.search(rx, q)
        if match:
            out[k] = match[1]
    if re.search(r"基期(?:期末)?留抵", q) and not re.search(
        r"(?<!基期)期末留抵|留抵余额", q
    ):
        out.pop("balance", None)
    for k, label in [
        ("balance", "期末留抵(?:税额)?|留抵余额"),
        ("base", "基期(?:期末)?留抵(?:税额)?"),
        ("cost", "修复成本"),
    ]:
        m = re.search(
            f"(?:{label})"
            + r"[为是约：:\s]*(\d{1,13}(?:\.\d{1,6})?)(?![\d.,])\s*(万|亿)?",
            q,
        )
        if m and not (k == "balance" and q[: m.start()].endswith("基期")):
            out[k] = str(Decimal(m[1]) * {"万": 10000, "亿": 100000000, None: 1}[m[2]])
    return {k: v for k, v in out.items() if len(v) < 32}


def validate(route, data):
    keys = required(route, data)
    missing = []
    errors = []
    values = {}
    for k in keys:
        spec = FIELDS[k]
        v = data.get(k, "")
        if v == "":
            missing.append(k)
            continue
        try:
            if k == "day":
                values[k] = date.fromisoformat(v)
            elif spec["options"]:
                if v not in spec["options"]:
                    raise ValueError
                values[k] = v
            else:
                if not re.fullmatch(r"\d{1,13}(?:\.\d{1,6})?", v):
                    raise ValueError
                x = Decimal(v)
                if (
                    x > spec["max"]
                    or (spec["whole"] and x != int(x))
                    or (spec["unit"] == "元" and x != x.quantize(Decimal(".01")))
                ):
                    raise ValueError
                values[k] = int(x) if spec["whole"] else x
        except (ValueError, InvalidOperation, OverflowError):
            errors.append(spec["label"] + "的取值无效")
    if "months" in values and values["months"] == 0:
        values.pop("reason", None)
    if "base" in values and "balance" in values and values["base"] > values["balance"]:
        errors.append("基期高于期末，未形成正增量，请核对适用口径")
    if values.get(values.get("repair_id")) == 0:
        errors.append("拟修复的事项没有扣分记录，请核对")
    return values, missing, errors
