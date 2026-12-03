"""政策文本要素抽取。

输入：抓取下来的纯文本
输出：条款切分 + 六类要素（文号、日期、金额、比例、期限、主体/行业）+ 质量指标

设计原则：
- 只做确定性抽取，不调用模型。抽取结果要能被人工逐条核对。
- 每条要素都保留原文片段（context），便于回溯与纠错。
- 抽不到就是抽不到，不用默认值填补——缺失率本身就是数据质量的信号。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# ---- 条款切分 ----

CLAUSE_PATTERNS = [
    re.compile(r"(第[一二三四五六七八九十百零]+条)"),          # 第X条
    re.compile(r"^([一二三四五六七八九十]+、)", re.M),           # 一、
    re.compile(r"([（(][一二三四五六七八九十]+[）)])"),          # （一）
]

# ---- 要素正则 ----

DOC_NO_RE = re.compile(
    r"[（(]?\s*(?:国家)?(?:税务总局|财政部|国务院)?(?:公告|令|通知|办法|决定)?\s*"
    r"(?:20\d{2})\s*年?\s*第?\s*\d+\s*号\s*[）)]?"
)
DATE_RE = re.compile(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日")
EFFECTIVE_RE = re.compile(r"自\s*((?:20\d{2})\s*年\s*(?:\d{1,2}\s*月\s*(?:\d{1,2}\s*日)?)?)\s*起")
DEADLINE_RE = re.compile(r"(?:执行|施行|有效期)?至\s*((?:20\d{2})\s*年\s*(?:\d{1,2}\s*月\s*(?:\d{1,2}\s*日)?)?)")

AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(亿元|万元|元)")
RATIO_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(%|％)")
PERIOD_RE = re.compile(r"(\d+)\s*(个工作日|个月|年|日|天)")

SUBJECT_WORDS = [
    "企业", "个体工商户", "自然人", "纳税人", "缴费人", "扣缴义务人",
    "小微企业", "中小微企业", "大型企业", "分支机构",
]
INDUSTRY_WORDS = [
    "制造业", "房地产开发经营业", "软件和信息技术服务业",
    "科学研究和技术服务业", "生态保护和环境治理业", "建筑业", "金融业",
]

NOISE_PATTERNS = [
    re.compile(r"扫一扫.{0,40}?分享"),
    re.compile(r"【\s*打印\s*】|【\s*关闭\s*】|【\s*字体[:：].{0,12}】"),
    re.compile(r"下一篇[:：].{0,60}"),
    re.compile(r"上一篇[:：].{0,60}"),
    re.compile(r"责任编辑[:：].{0,20}"),
    re.compile(r"网站地图|联系我们|版权声明|京ICP备\d+号"),
    re.compile(r"当前位置[:：].{0,80}"),
]


@dataclass
class Clause:
    no: str
    text: str


@dataclass
class Element:
    kind: str
    value: str
    context: str
    position: int

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "value": self.value, "context": self.context[:60], "pos": self.position}


@dataclass
class Extraction:
    clauses: list[Clause] = field(default_factory=list)
    elements: list[Element] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def by_kind(self, kind: str) -> list[Element]:
        return [e for e in self.elements if e.kind == kind]

    def to_dict(self) -> dict[str, Any]:
        grouped: dict[str, list[str]] = {}
        for e in self.elements:
            grouped.setdefault(e.kind, [])
            if e.value not in grouped[e.kind]:
                grouped[e.kind].append(e.value)
        return {
            "clauses": [{"no": c.no, "text": c.text} for c in self.clauses],
            "elements": grouped,
            "stats": self.stats,
        }


CN_DIGITS = {"零": 0, "一": 1, "两": 2, "二": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
CN_UNITS = {"十": 10, "百": 100, "千": 1000, "万": 10000}


def cn_to_num(s: str) -> float:
    """中文数字转阿拉伯数字，支持"十三""一百二十""十三点五"。"""
    if not s:
        return 0.0
    if "点" in s:
        left, right = s.split("点", 1)
        frac = cn_to_num(right) / (10 ** max(1, len(right)))
        return cn_to_num(left) + frac

    total = 0      # 已结算的"万"段
    section = 0    # 当前"万"段内累计
    digit = 0
    for ch in s:
        if ch in CN_DIGITS:
            digit = CN_DIGITS[ch]
        elif ch == "万":
            section = (section + digit) * 10000
            total += section
            section = 0
            digit = 0
        elif ch in CN_UNITS:
            unit = CN_UNITS[ch]
            if digit == 0:
                digit = 1
            section += digit * unit
            digit = 0
    return float(total + section + digit)


CN_PERCENT_RE = re.compile(r"百分之([一二三四五六七八九十零点]+)")
CN_AMOUNT_RE = re.compile(r"([零一二两三四五六七八九十百千万]+?)(万元|亿元|元)")


def normalize_numbers(text: str) -> str:
    """把中文数值表达统一成阿拉伯数字。

    政策文本里"百分之十三"和"13%"混用，不归一化会导致要素抽取漏掉一半。
    """
    def pct(m: re.Match[str]) -> str:
        value = cn_to_num(m.group(1))
        return f"{value:g}%"

    def amt(m: re.Match[str]) -> str:
        value = cn_to_num(m.group(1))
        return f"{value:g}{m.group(2)}"

    out = CN_PERCENT_RE.sub(pct, text)
    out = CN_AMOUNT_RE.sub(amt, out)
    return out


def clean(text: str) -> str:
    """去噪声、规范化数值与空白。

    注意：数值会被归一化（百分之十三 → 13%），原文可通过 url 回溯。
    """
    out = text
    for pat in NOISE_PATTERNS:
        out = pat.sub(" ", out)
    # 全角数字与百分号 -> 半角
    table = str.maketrans("０１２３４５６７８９％", "0123456789%")
    out = out.translate(table)
    out = normalize_numbers(out)
    out = out.replace("\u3000", " ").replace("\xa0", " ")
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def split_clauses(text: str) -> list[Clause]:
    """按条款标记切分。找不到条款标记时，按段落切。"""
    for pattern in CLAUSE_PATTERNS:
        marks = list(pattern.finditer(text))
        if len(marks) >= 3:
            clauses: list[Clause] = []
            for i, m in enumerate(marks):
                start = m.end()
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                body = text[start:end].strip()
                if len(body) >= 6:
                    clauses.append(Clause(no=m.group(1), text=body))
            if clauses:
                return clauses

    paras = [p.strip() for p in text.split("\n") if len(p.strip()) >= 12]
    return [Clause(no=f"P{i+1}", text=p) for i, p in enumerate(paras)]


def _push(elements: list[Element], kind: str, value: str, text: str, start: int, end: int) -> None:
    lo = max(0, start - 24)
    hi = min(len(text), end + 24)
    elements.append(Element(kind=kind, value=value, context=text[lo:hi].strip(), position=start))


def extract_elements(text: str) -> list[Element]:
    elements: list[Element] = []

    for m in DOC_NO_RE.finditer(text):
        value = re.sub(r"\s+", "", m.group(0)).strip("（）()")
        if len(value) >= 8:
            _push(elements, "doc_no", value, text, m.start(), m.end())

    for m in EFFECTIVE_RE.finditer(text):
        _push(elements, "effective", re.sub(r"\s+", "", m.group(1)), text, m.start(), m.end())

    for m in DEADLINE_RE.finditer(text):
        _push(elements, "deadline", re.sub(r"\s+", "", m.group(1)), text, m.start(), m.end())

    for m in DATE_RE.finditer(text):
        _push(elements, "date", f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}",
              text, m.start(), m.end())

    for m in AMOUNT_RE.finditer(text):
        _push(elements, "amount", f"{m.group(1)}{m.group(2)}", text, m.start(), m.end())

    for m in RATIO_RE.finditer(text):
        _push(elements, "ratio", f"{m.group(1)}%", text, m.start(), m.end())

    for m in PERIOD_RE.finditer(text):
        _push(elements, "period", f"{m.group(1)}{m.group(2)}", text, m.start(), m.end())

    for word in SUBJECT_WORDS:
        idx = text.find(word)
        if idx >= 0 and text.count(word) >= 1:
            _push(elements, "subject", word, text, idx, idx + len(word))

    for word in INDUSTRY_WORDS:
        idx = text.find(word)
        if idx >= 0:
            _push(elements, "industry", word, text, idx, idx + len(word))

    return elements


ELEMENT_KINDS = ["doc_no", "effective", "deadline", "amount", "ratio", "period", "subject", "industry"]
CORE_KINDS = ["doc_no", "amount", "ratio", "period"]  # 可计算性最关键的几类


def extract(text: str) -> Extraction:
    cleaned = clean(text)
    clauses = split_clauses(cleaned)
    elements = extract_elements(cleaned)

    counts = {k: len([e for e in elements if e.kind == k]) for k in ELEMENT_KINDS}
    present_core = [k for k in CORE_KINDS if counts[k] > 0]
    completeness = len(present_core) / len(CORE_KINDS)

    quant_signals = len(re.findall(r"\d+(?:\.\d+)?\s*(?:%|万元|亿元|元|个月|个工作日)", cleaned))

    stats = {
        "chars": len(cleaned),
        "quant_signals": quant_signals,
        "clauses": len(clauses),
        "elements": len(elements),
        "counts": counts,
        "core_present": present_core,
        "completeness": round(completeness, 2),
        "mean_clause_chars": round(len(cleaned) / max(1, len(clauses)), 1),
    }
    return Extraction(clauses=clauses, elements=elements, stats=stats)
