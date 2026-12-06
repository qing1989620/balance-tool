"""分析接口：PCI、时点决策、触达漏斗。

这三个端点对应文档里的 M1 / M2 / M3，全部为确定性计算，不调用模型。
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from app.api.deps import Deps
from engine import pci as pci_engine
from engine import pci_v2, policy_funnel, policy_funnel_bayes
from engine.credit_plan import compare_pay_days, plan
from engine.models import EnterpriseProfile

router = APIRouter(prefix="/analysis", tags=["analysis"])

_DATA = Path(__file__).resolve().parents[3] / "data"


@router.get("/pci")
def pci_report() -> list[dict[str, Any]]:
    """返回本地语料的 PCI 排名（由 scripts/analyze_pci.py 生成）。"""
    path = _DATA / "pci_report.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="尚未生成 PCI 报告，请先运行 scripts/analyze_pci.py")
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/pci/analyze")
def pci_analyze(payload: dict[str, str]) -> dict[str, Any]:
    """对任意文本即时计算 PCI。"""
    text = payload.get("text", "")
    if len(text) < 200:
        raise HTTPException(status_code=400, detail="文本过短，至少 200 字")
    return pci_engine.analyze(text).to_dict()


@router.get("/pci-v2")
def pci_v2_report() -> dict[str, Any]:
    """Bradley–Terry 成对比较 + bootstrap CI（由 scripts/validate_pci_v2.py 生成）。"""
    path = _DATA / "pci_v2.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="尚未生成 PCI v2 报告，请先运行 scripts/validate_pci_v2.py")
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/pci-v2/analyze")
def pci_v2_analyze(payload: dict[str, str]) -> dict[str, Any]:
    """对任意文本抽特征；未参与成对比较集时不伪造 BT 分数。"""
    text = payload.get("text", "")
    if len(text) < 200:
        raise HTTPException(status_code=400, detail="文本过短，至少 200 字")
    return pci_v2.analyze_text(text)


@router.post("/plan")
def plan_endpoint(
    profile: EnterpriseProfile,
    deps: Deps,
    pay_day: int = 0,
    horizon_days: int = 180,
    capital_rate: float = 0.06,
    as_of: date | None = None,
) -> dict[str, Any]:
    """时点决策：给定补缴日，返回收益曲线与最优申请日。"""
    return plan(
        profile,
        pay_day=pay_day,
        horizon_days=horizon_days,
        capital_rate=capital_rate,
        as_of=as_of,
    )


@router.post("/compare-pay-days")
def compare_endpoint(
    profile: EnterpriseProfile,
    deps: Deps,
    as_of: date | None = None,
) -> dict[str, Any]:
    """对比不同补缴日的净收益。"""
    return compare_pay_days(profile, as_of=as_of)


@router.get("/funnel/scenarios")
def funnel_scenarios() -> list[dict[str, str]]:
    return policy_funnel.list_scenarios()


@router.get("/funnel/{key}")
def funnel_detail(
    key: str,
    samples: int = 100_000,
    correlation: float = 0.0,
) -> dict[str, Any]:
    """correlation > 0 时用 Gaussian copula 放宽"各层独立"假设。"""
    scenario = policy_funnel.SCENARIOS.get(key)
    if scenario is None:
        raise HTTPException(status_code=404, detail=f"未知场景：{key}")
    return policy_funnel.simulate(
        scenario,
        samples=min(max(samples, 1000), 300_000),
        correlation=max(0.0, min(0.9, correlation)),
    )


@router.get("/funnel/{key}/bayes")
def funnel_bayes(
    key: str,
    samples: int = 20_000,
    seed: int = 42,
    sensitivity: bool = True,
) -> dict[str, Any]:
    """M3 贝叶斯分层漏斗：Beta 先验 + 精度超先验 + 先验敏感性。"""
    try:
        return policy_funnel_bayes.analyze(
            key,
            samples=min(max(samples, 1000), 100_000),
            seed=seed,
            sensitivity=sensitivity,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"未知场景：{key}") from exc


@router.get("/validation")
def pci_validation() -> dict[str, Any]:
    """PCI 效度诊断结果（由 scripts/validate_pci.py 生成）。"""
    path = _DATA / "pci_validation.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="尚未生成效度报告，请先运行 scripts/validate_pci.py")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/ratings")
def llm_ratings() -> dict[str, Any]:
    """5 位独立评分者的打分与一致性（由 scripts/llm_rate_policies.py 生成）。"""
    path = _DATA / "llm_ratings.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="尚未生成评分结果")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/audit")
def rule_audit() -> dict[str, Any]:
    """规则库覆盖率审计：哪些政策已建模，哪些还只是文本。"""
    from engine import rule_audit as audit_engine  # noqa: PLC0415

    return audit_engine.audit()


@router.get("/graph")
def policy_graph() -> dict[str, Any]:
    """政策知识图谱（文件级）。"""
    from engine import policy_graph as graph_engine  # noqa: PLC0415

    return graph_engine.build()


@router.get("/knowledge-graph")
def knowledge_graph() -> dict[str, Any]:
    """政策 → 规则库 → 权益 的两层图谱。未建模政策如实列在 gaps。"""
    from engine import knowledge_graph as kg  # noqa: PLC0415

    return kg.build()


@router.get("/policy-changes")
def policy_changes() -> dict[str, Any]:
    """原文变更检测。

    两条线一起给：
    - 语料 vs 人工基线（diff）：口径依据有没有被换掉
    - 每日自动抓取的自我比对（auto_status）：最近一次跑没跑、有没有动
    都只报警，不改规则库。
    """
    from engine import policy_watch  # noqa: PLC0415

    return {**policy_watch.diff(), "auto": policy_watch.auto_status()}
