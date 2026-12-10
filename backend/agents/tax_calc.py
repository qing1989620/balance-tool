"""税务测算 Agent：只编排，不计算。

两条入口：
    run_deterministic()  —— 纯确定性 workflow，不需模型、不需网络，供 API 与测试使用
    run_with_model()     —— 在确定性结果之上，让模型生成解释文本（可选）
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic_ai import RunContext

from agents import tools
from app.core.config import settings
from agents.base import ModelConfig, build_agent
from agents.deps import AgentDeps
from agents.instructions import tax_calc as calc_instructions
from agents.outputs.tax_calc import CalcOutput, KeyNumber
from app.core.usage import estimate_llm_cost, log_usage
from engine.models import DecisionResult, EnterpriseProfile
from runtime.audit import append_decision
from runtime.trace import Trace


# ---------------- 确定性主链路 ----------------

def run_deterministic(deps: AgentDeps, profile: EnterpriseProfile) -> dict[str, Any]:
    """不经过模型，直接执行三步推演并返回结构化结果。

    这是系统的"真值来源"：即使模型胡说，这里的结果也不会变。
    """
    trace = Trace(tenant_id=deps.tenant.tenant_id)

    with trace.span("engine.credit", "engine", profile=profile.name):
        credit_result = deps.credit.evaluate(profile)

    with trace.span("engine.refund", "engine", grade=credit_result.grade.value):
        refund_result = deps.refund.evaluate(profile, credit_result.grade)

    with trace.span("engine.decision", "engine"):
        decision: DecisionResult = deps.decision.simulate(profile)

    payload = {
        "credit": credit_result.model_dump(mode="json"),
        "refund": refund_result.model_dump(mode="json"),
        "decision": decision.model_dump(mode="json"),
    }
    audit = append_decision(
        tenant_id=deps.tenant.tenant_id,
        action="decision.full",
        input_payload=profile.model_dump(mode="json"),
        output_payload=payload,
        trace=trace,
    )
    return {
        **payload,
        "trace": trace.to_dict(),
        "audit": audit,
    }


# ---------------- 带模型的解释链路 ----------------

def build_calc_agent(config: ModelConfig | None = None):
    """构建测算解释 Agent，挂载只读工具。"""

    agent = build_agent(
        output_type=CalcOutput,
        instructions=calc_instructions.SYSTEM_PROMPT,
        config=config,
        name="tax_calc",
    )

    @agent.tool
    def credit_evaluate(ctx: RunContext[AgentDeps], profile: EnterpriseProfile) -> dict[str, Any]:
        """推演信用得分与等级。"""
        return tools.tool_credit_evaluate(ctx.deps, profile)

    @agent.tool
    def refund_evaluate(ctx: RunContext[AgentDeps], profile: EnterpriseProfile) -> dict[str, Any]:
        """测算留抵退税资格与金额。"""
        return tools.tool_refund_evaluate(ctx.deps, profile)

    @agent.tool
    def decision_simulate(ctx: RunContext[AgentDeps], profile: EnterpriseProfile) -> dict[str, Any]:
        """对比三条决策路径的净现金流。"""
        return tools.tool_decision_simulate(ctx.deps, profile)

    return agent


def run_with_model(
    deps: AgentDeps,
    profile: EnterpriseProfile,
    config: ModelConfig | None = None,
) -> CalcOutput:
    """先算真值，再让模型解释。模型不接触计算过程。"""
    truth = run_deterministic(deps, profile)
    decision = truth["decision"]
    cfg = config or ModelConfig.from_env()
    path = next(
        (p for p in decision["paths"] if p["id"] == decision["recommended_path_id"]),
        None,
    )

    def deterministic_output(reason: str = "") -> CalcOutput:
        return CalcOutput(
            summary=decision["summary"],
            recommended_path=decision["recommended_path_id"],
            key_numbers=[
                KeyNumber(label="信用得分", value=truth["credit"]["final_score"], unit="分", source="engine"),
                KeyNumber(label="可退税额", value=truth["refund"]["refundable_amount"], source="engine"),
                KeyNumber(label="补缴成本", value=path["cost"] if path else 0, source="engine"),
                KeyNumber(label="净现金流", value=path["net_cash"] if path else 0, source="engine"),
            ],
            risks=truth["refund"]["blocked_reasons"] + ([reason] if reason else []),
            next_actions=path["actions"] if path else [],
            policy_citations=decision["policy_citations"],
            assumptions=decision["assumptions"],
            confidence="high",
            needs_human_review=True,
            paths=[p for p in decision["paths"]],
        )

    # 离线演示：不让 TestModel 编造解释，直接返回确定性结果
    if cfg.provider == "test":
        return deterministic_output("当前为离线演示模式，仅返回引擎计算结果")

    # 若模型不可用（未配 key），退化为确定性摘要，保证功能不中断
    try:
        started = datetime.now(timezone.utc)
        agent = build_calc_agent(cfg)
        prompt = (
            "以下是确定性引擎返回的推演结果，请据此生成面向代账师的解释。"
            "不得修改任何数字。\n\n"
            f"企业：{profile.name}\n"
            f"信用等级：{truth['credit']['grade']}，得分 {truth['credit']['final_score']}\n"
            f"可退税额：{truth['refund']['refundable_amount']}\n"
            f"推荐路径：{decision['recommended_path_id']}\n"
            f"摘要：{decision['summary']}\n"
            f"阻断项：{truth['refund']['blocked_reasons']}\n"
            f"路径明细：{decision['paths']}\n"
        )
        result = agent.run_sync(
            prompt,
            deps=deps,
            timeout=settings.llm_timeout,
            retries=settings.llm_max_retries,
        )
        output = result.output
        output.paths = [p for p in decision["paths"]]
        usage = result.usage()
        tokens_in = int(getattr(usage, "request_tokens", 0) or 0)
        tokens_out = int(getattr(usage, "response_tokens", 0) or 0)
        duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        log_usage(
            kind="llm_calc",
            provider=cfg.provider,
            model=cfg.model_name,
            status="success",
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_cny=estimate_llm_cost(tokens_in, tokens_out),
            duration_ms=duration_ms,
            question=f"企业测算：{profile.name}",
            answer_summary=output.summary,
        )
        return output
    except Exception as exc:  # noqa: BLE001
        log_usage(
            kind="llm_calc",
            provider=cfg.provider,
            model=cfg.model_name,
            status="fail",
            question=f"企业测算：{profile.name}",
            error=str(exc),
        )
        return deterministic_output(f"模型解释不可用：{exc}")
