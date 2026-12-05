"""把 OCR 出来的文字解析成"可填进档案的字段建议"。

三条纪律：
1. **只给建议，不直接写入**。识别错一个数字，测算结果就全错，必须让人确认。
2. **每个建议都带原文片段**，用户能立刻判断是不是被 OCR 读错了。
3. **不做推断**：没识别到就返回空，不用"常见值"补齐——那是造数据。

单位处理：中文票据常见"万元"与千分位逗号，统一换算成元；
比例保留百分数原值（0.13 与 13% 都归一到 0.13）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

# 字段 → (显示名, 类型, 标签正则)。顺序即匹配优先级：
# "新增留抵税额" 必须排在 "留抵税额" 前面，否则会被截成后半段。
_FIELDS: list[tuple[str, str, str, str]] = [
    ("new_excess_credit", "新增留抵税额", "amount", r"(新增留抵税额|新增留抵)"),
    # 负向断言：同句出现"新增留抵税额"时不能把后面那串数字当成期末留抵
    ("excess_input_credit", "期末留抵税额", "amount", r"(?<!新增)(?:期末留抵税额|留抵税额|留抵余额)"),
    ("input_ratio", "进项构成比例", "ratio", r"(进项构成比例|进项比例)"),
    ("social_insurance_arrears", "社保欠缴金额", "amount", r"(社保[^\n]{0,6}(欠缴|欠费)|欠缴社保)"),
    ("tax_penalty_times", "偷税处罚次数", "count", r"(处罚次数|被处罚\s*(\d+)\s*次)"),
    ("name", "纳税人名称", "text", r"(纳税人名称|企业名称|公司名称|单位名称)"),
    ("established_years", "经营年限", "years", r"(成立日期|成立时间|注册日期|经营年限)"),
]

_INDUSTRY_HINTS: list[tuple[str, str]] = [
    (r"制造|生产|加工|工厂", "制造业"),
    (r"软件|信息技术|系统开发", "软件和信息技术服务业"),
    (r"科学研究|技术研发|研究院", "科学研究和技术服务业"),
    (r"生态|环境治理|环保", "生态保护和环境治理业"),
    (r"房地产|置业|地产开发", "房地产开发经营业"),
]

_AMOUNT_RE = re.compile(r"(-?\d[\d,，]*(?:\.\d+)?)\s*(万元|万|元)?")
_RATIO_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_DATE_RE = re.compile(r"(\d{4})\s*[-年/.]\s*(\d{1,2})")


@dataclass(frozen=True)
class Suggestion:
    field: str
    label: str
    value: object
    display: str
    line: str
    confidence: str  # high（同行命中）| medium（下一行命中）

    def to_dict(self) -> dict[str, object]:
        return {
            "field": self.field,
            "label": self.label,
            "value": self.value,
            "display": self.display,
            "line": self.line,
            "confidence": self.confidence,
        }


def _to_amount(num: str, unit: str | None) -> float:
    value = float(num.replace(",", "").replace("，", ""))
    if unit in ("万元", "万"):
        value *= 10_000
    return round(value, 2)


def _fmt_amount(v: float) -> str:
    return f"{v:,.2f} 元"


def _pick_after(line: str, label_re: re.Pattern[str]) -> tuple[str, str] | None:
    """在标签之后取第一个数值。返回 (原值串, 单位)。"""
    m = label_re.search(line)
    if not m:
        return None
    tail = line[m.end():]
    am = _AMOUNT_RE.search(tail)
    if not am:
        return None
    return am.group(1), (am.group(2) or "")


def _pick_first_amount(line: str) -> tuple[str, str] | None:
    """整行取第一个数值（用于"标签一行、数值下一行"的票据版式）。"""
    am = _AMOUNT_RE.search(line)
    if not am:
        return None
    return am.group(1), (am.group(2) or "")


def _resolve(kind: str, line: str, rx: re.Pattern[str], offset_mode: bool, today: date) -> object | None:
    """在给定行里取出该类型的值。offset_mode=True 表示"标签不在本行"。"""
    if kind == "amount":
        picked = _pick_first_amount(line) if offset_mode else _pick_after(line, rx)
        if not picked:
            return None
        value = _to_amount(*picked)
        return value if value > 0 else None

    if kind == "ratio":
        tail = line if offset_mode else line[rx.search(line).end():]
        rm = _RATIO_RE.search(tail or "")
        if not rm:
            return None
        value = round(float(rm.group(1)) / 100, 4)
        return value if 0 < value <= 1 else None

    if kind == "count":
        tail = line if offset_mode else line[rx.search(line).end():]
        cm = re.search(r"(\d+)", tail or "")
        return int(cm.group(1)) if cm else None

    if kind == "years":
        dm = _DATE_RE.search(line)
        if dm:
            years = today.year - int(dm.group(1))
            return years if 0 <= years <= 80 else None
        ym = re.search(r"(\d+(?:\.\d+)?)\s*年", line)
        return float(ym.group(1)) if ym else None

    if kind == "text":
        raw = line if offset_mode else line[rx.search(line).end():]
        raw = re.sub(r"^[：:\s]+", "", raw).strip()
        raw = re.split(r"\s{2,}|[，,；;]", raw)[0].strip()
        return raw if 2 <= len(raw) <= 40 else None

    return None


def _display(kind: str, value: object) -> str:
    if kind == "amount":
        return _fmt_amount(float(value))
    if kind == "ratio":
        return f"{float(value) * 100:.2f}%"
    if kind == "count":
        return f"{value} 次"
    if kind == "years":
        return f"{value:g} 年"
    return str(value)


def parse(text: str, today: date | None = None) -> dict[str, object]:
    """解析识别文本，返回字段建议。"""
    today = today or date.today()
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    suggestions: list[Suggestion] = []
    matched_fields: set[str] = set()

    for field, label, kind, pattern in _FIELDS:
        if field in matched_fields:
            continue
        rx = re.compile(pattern)

        for idx, line in enumerate(lines):
            if not rx.search(line):
                continue

            # 本行命中标签：优先取标签之后的数值
            hit = _resolve(kind, line, rx, offset_mode=False, today=today)
            if hit is not None:
                suggestions.append(Suggestion(field, label, hit, _display(kind, hit), line, "high"))
                matched_fields.add(field)
                break

            # 标签一行、数值下一行：只在下一行没有同类标签时才借值，避免串行
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
            if nxt and not rx.search(nxt):
                hit = _resolve(kind, nxt, rx, offset_mode=True, today=today)
                if hit is not None:
                    suggestions.append(Suggestion(field, label, hit, _display(kind, hit), nxt, "medium"))
                    matched_fields.add(field)
                    break

    industry = None
    for pattern, name in _INDUSTRY_HINTS:
        if re.search(pattern, text or ""):
            industry = {"field": "industry", "label": "行业（按关键词推断）", "value": name,
                        "display": name, "line": "关键词命中", "confidence": "medium"}
            break

    return {
        "fields": [s.to_dict() for s in suggestions],
        "industry_hint": industry,
        "suggest_count": len(suggestions) + (1 if industry else 0),
        "note": "识别结果只作为填写建议，请逐项核对原文后再确认；平台不会自动写入档案。",
    }
