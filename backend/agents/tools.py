"""Agent 可用的工具函数薄封装。

薄封装的含义：工具层只做参数转换与调用，不实现任何业务规则。
所有规则在 engine/ 中，所有权限判定在 runtime/permissions.py 中。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.deps import AgentDeps
from engine import cashflow, credit, refund
from engine.models import EnterpriseProfile
from runtime.registry import RiskLevel, ToolRegistry, ToolSpec

_RULES_DIR = Path(__file__).resolve().parent.parent / "rules"


def _load_rules(name: str) -> dict[str, Any]:
    return json.loads((_RULES_DIR / f"{name}.json").read_text(encoding="utf-8"))


# ---------------- 工具实现 ----------------

def tool_credit_evaluate(deps: AgentDeps, profile: EnterpriseProfile) -> dict[str, Any]:
    """推演信用得分与等级。只读计算。"""
    result = deps.credit.evaluate(profile)
    return result.model_dump(mode="json")


def tool_refund_evaluate(deps: AgentDeps, profile: EnterpriseProfile) -> dict[str, Any]:
    """测算留抵退税资格与金额。只读计算。"""
    grade = deps.credit.evaluate(profile).grade
    result = deps.refund.evaluate(profile, grade)
    return result.model_dump(mode="json")


def tool_decision_simulate(deps: AgentDeps, profile: EnterpriseProfile) -> dict[str, Any]:
    """联合决策推演：三条路径的净现金流对比。只读计算。"""
    result = deps.decision.simulate(profile)
    return result.model_dump(mode="json")


def tool_repair_preview(deps: AgentDeps, profile: EnterpriseProfile, item_ids: list[str], days_elapsed: int = 3) -> dict[str, Any]:
    """模拟修复指定扣分项后的得分变化。只读计算。"""
    return credit.repair_preview(profile, item_ids, days_elapsed)


def _ngrams(text: str, n: int = 2) -> set[str]:
    """按字符切 n-gram，用于中文无分词器时的近似匹配。"""
    clean = "".join(ch for ch in text if ch.strip())
    return {clean[i : i + n] for i in range(max(0, len(clean) - n + 1))}


# 领域词表：同一概念的不同表述。政策检索必须做这一步，
# 否则"社保欠缴"匹配不到"社会保险费欠缴"。
_TERM_GROUPS: list[set[str]] = [
    {"修复", "纠正", "整改", "补救"},
    {"信用", "等级", "级别", "评价", "评级"},
    {"社保", "社会保险", "养老保险", "缴费", "欠缴"},
    {"退税", "留抵", "退还", "增量留抵"},
    {"零申报", "应纳税额为0", "应纳税额为零", "零税负"},
    {"发票", "开票", "数电发票"},
    {"D级", "直接判D", "严重失信"},
    {"A级", "评A", "A 级"},
    # C 端概念：不补这些，个人扣除类问题会因领域分为 0 被过滤
    {"婴幼儿", "子女教育", "照护", "子女"},
    {"赡养", "老人", "独生"},
    {"继续教育", "学历", "职业资格"},
    {"大病医疗", "医疗", "自付"},
    {"住房贷款", "房贷", "首套"},
    {"住房租金", "房租", "租金"},
    {"养老金", "个人养老金", "缴存"},
    {"年终奖", "全年一次性奖金", "奖金"},
    {"汇算", "汇算清缴", "年度汇算"},
    # 用工与治理
    {"残保金", "残疾人", "就业保障金"},
    {"注册资本", "认缴", "实缴", "出资"},
    {"重点群体", "创业", "扣减", "个体经营"},
]


def _domain_hits(query: str, text: str) -> tuple[int, int]:
    """返回 (查询命中的领域概念数, 其中在文本中出现的概念数)。"""
    mentioned = 0
    matched = 0
    for group in _TERM_GROUPS:
        if any(term in query for term in group):
            mentioned += 1
            if any(term in text for term in group):
                matched += 1
    return mentioned, matched


def _flatten_entries(node: Any, trail: str = "") -> list[dict[str, str]]:
    """把规则 JSON 扁平化为可引用的条目：{name, text, clause}。"""
    out: list[dict[str, str]] = []
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        out.append({"name": f"{node}", "text": f"{node}", "clause": ""})
        return out
    if isinstance(node, str):
        # 纯字符串列表（如直接判 D 的十条情形），每条单独成项
        if len(node) >= 4:
            out.append({"name": node[:14], "text": node, "clause": ""})
        return out
    if isinstance(node, dict):
        label = str(node.get("name") or node.get("rule") or node.get("id") or trail or "")
        detail_parts = [
            str(node[k])
            for k in ("condition", "note", "rule", "exception", "deduct", "unit")
            if k in node and node[k] not in (None, "")
        ]
        # 数值字段单独格式化：直接 str 会拼成 "2000；孩"，读起来像乱码
        if "monthly_per_unit" in node:
            unit = str(node.get("unit") or "")
            suffix = f"/每{unit}" if unit else ""
            detail_parts.insert(0, f"每月 {node['monthly_per_unit']} 元{suffix}")
        for rate_key in ("withdraw_rate", "ratio_new", "ratio_excess"):
            if rate_key in node and isinstance(node[rate_key], (int, float)):
                detail_parts.append(f"{float(node[rate_key]):.0%}")
        if "months" in node and isinstance(node["months"], int):
            detail_parts.append(f"{node['months']} 个月")
        if "monthly_only_child" in node:
            detail_parts.append(f"独生每月 {node['monthly_only_child']} 元")
        if "monthly_shared_cap" in node:
            detail_parts.append(f"非独生每人不超过 {node['monthly_shared_cap']} 元")
        if "annual_cap" in node:
            detail_parts.append(f"年限额 {node['annual_cap']} 元")
        if "threshold" in node:
            detail_parts.append(f"起付 {node['threshold']} 元")
        if "restore_ratio" in node and node["restore_ratio"] is not None:
            ratio = float(node["restore_ratio"])
            detail_parts.append(f"按 {ratio:.0%} 修复")
        if "exempt_below_employees" in node:
            detail_parts.append(f"{node['exempt_below_employees']} 人以下免征")
        if "deadline" in node:
            detail_parts.append(f"截止 {node['deadline']}")
        if "max_period_years" in node:
            detail_parts.append(f"最长 {node['max_period_years']} 年")
        if "pay_ratio" in node:
            detail_parts.append(f"按应缴额 {float(node['pay_ratio']):.0%} 缴纳")
        if "annual_income" in node:
            pass

        clause = str(node.get("clause") or "")
        if not detail_parts and (clause or label):
            # 只有 name + clause 的条目（如"不可评 A 的四种情形"）不能丢
            detail_parts = [clause] if clause else [label]
        if label and detail_parts:
            out.append(
                {
                    "name": label,
                    "text": "；".join(detail_parts)[:180],
                    "clause": clause,
                }
            )
        for key, value in node.items():
            if isinstance(value, (dict, list)):
                out.extend(_flatten_entries(value, trail=trail or key))
    elif isinstance(node, list):
        for item in node:
            out.extend(_flatten_entries(item, trail=trail))
    return out


def _excerpts(rules: dict[str, Any], keyword: str, limit: int = 6) -> list[dict[str, str]]:
    """挑出与问题最相关的规则条目，供模型引用具体条件而不是文件标题。"""
    entries = _flatten_entries(rules)
    query = _ngrams(keyword)

    scored: list[tuple[float, dict[str, str]]] = []
    for entry in entries:
        blob = f"{entry['name']}{entry['text']}{entry['clause']}"
        ngram = len(query & _ngrams(blob)) / len(query) if query else 0.0
        mentioned, matched = _domain_hits(keyword, blob)
        domain = matched / mentioned if mentioned else 0.0
        score = 0.45 * ngram + 0.55 * domain
        if score >= 0.15:
            scored.append((score, entry))

    scored.sort(key=lambda x: x[0], reverse=True)
    picked = [entry for _, entry in scored[:limit]]
    # 至少给 2 条：只有 1 条时，回答容易只覆盖一种情形而漏掉并列项
    if len(picked) < 2:
        for _, entry in scored[limit:]:
            picked.append(entry)
            if len(picked) >= 2:
                break
    return picked


def tool_search_policy(deps: AgentDeps, keyword: str, limit: int = 5) -> list[dict[str, Any]]:
    """在本地规则库中做关键词检索。

    当前是最小可用实现：字符 bigram 重合度打分 + 原文子串加权。
    后续替换为 BM25 + 向量混合检索，接口保持不变。
    """
    query = _ngrams(keyword)
    if not query:
        return []

    scored: list[tuple[float, dict[str, Any]]] = []
    # 四个规则库都要检索：只查 credit/refund 时，C 端与用工类问题会全部落空
    for name in ("credit_rules", "refund_rules", "individual_rules", "employer_rules"):
        rules = _load_rules(name)
        meta = rules.get("meta", {})
        text = json.dumps(rules, ensure_ascii=False)
        body = _ngrams(text)

        ngram_overlap = len(query & body) / len(query)
        if keyword and keyword in text:
            ngram_overlap += 0.5

        mentioned, matched = _domain_hits(keyword, text)
        domain_score = matched / mentioned if mentioned else 0.0

        # 领域概念命中权重更高：中文政策检索里语义对齐比字面重合更重要
        score = 0.4 * ngram_overlap + 0.6 * domain_score
        if score < 0.2:
            continue
        scored.append(
            (
                score,
                {
                    "rule_set": name,
                    "source": meta.get("source", ""),
                    "source_url": meta.get("source_url", ""),
                    "effective_from": meta.get("effective_from", ""),
                    "verified_at": meta.get("verified_at", ""),
                    "score": round(score, 2),
                    "excerpts": _excerpts(rules, keyword),
                },
            )
        )

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:limit]]


# ---------------- 注册表装配 ----------------

def build_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="credit_evaluate",
            description="根据企业输入推演纳税缴费信用得分与等级（A/B/M/C/D）",
            risk=RiskLevel.READ,
            handler=tool_credit_evaluate,
        )
    )
    reg.register(
        ToolSpec(
            name="refund_evaluate",
            description="测算增值税留抵退税资格与可退金额，含行业分档与五项资格校验",
            risk=RiskLevel.READ,
            handler=tool_refund_evaluate,
        )
    )
    reg.register(
        ToolSpec(
            name="decision_simulate",
            description="对比三条决策路径（不修复/即时修复/守信加分后）的净现金流",
            risk=RiskLevel.READ,
            handler=tool_decision_simulate,
        )
    )
    reg.register(
        ToolSpec(
            name="repair_preview",
            description="模拟修复指定扣分项后的信用得分变化",
            risk=RiskLevel.READ,
            handler=tool_repair_preview,
        )
    )
    reg.register(
        ToolSpec(
            name="search_policy",
            description="检索本地政策规则库，返回政策来源与生效信息",
            risk=RiskLevel.READ,
            handler=tool_search_policy,
        )
    )
    return reg
