"""税务政策问答 Agent。

单 Agent 直连，不引入子 Agent——因为问答是一次检索+一次生成，
没有需要动态调度的分支。这正是"能确定性完成就不要多 Agent"的实践。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic_ai import RunContext

import logging

from agents import tools
from agents.base import ModelConfig, build_agent
from agents.deps import AgentDeps
from agents.instructions import tax_qa as qa_instructions
from agents.outputs.tax_qa import Citation, TaxAnswer
from app.core.config import settings
from app.core.usage import estimate_llm_cost, log_usage

logger = logging.getLogger(__name__)


def build_qa_agent(config: ModelConfig | None = None):
    agent = build_agent(
        output_type=TaxAnswer,
        instructions=qa_instructions.SYSTEM_PROMPT,
        config=config,
        name="tax_qa",
    )

    @agent.tool
    def search_policy(ctx: RunContext[AgentDeps], keyword: str) -> list[dict[str, Any]]:
        """检索本地政策规则库，返回政策来源与生效信息。"""
        return tools.tool_search_policy(ctx.deps, keyword)

    return agent


def _fallback(hits: list[dict[str, Any]], reason: str) -> TaxAnswer:
    if hits:
        return TaxAnswer(
            conclusion="已在本地规则库中检索到相关政策，但当前未配置模型，无法生成自然语言解释。",
            basis=[
                Citation(
                    doc_no=h["source"],
                    clause="",
                    quote=(
                        "；".join(
                            f"{e['name']}：{e['text']}" for e in h.get("excerpts", [])[:6]
                        )
                        or f"生效日期 {h['effective_from']}，核验于 {h['verified_at']}"
                    ),
                )
                for h in hits
            ],
            caveats=[reason, "请人工阅读政策原文后判断"],
            confidence="low",
            needs_human_review=True,
        )
    return TaxAnswer(
        conclusion="未检索到相关政策依据，请补充关键词或人工查询官方原文。",
        basis=[],
        caveats=[reason],
        confidence="low",
        needs_human_review=True,
    )


def answer_with_usage(
    deps: AgentDeps, question: str, config: ModelConfig | None = None
) -> tuple[TaxAnswer, dict[str, Any]]:
    """回答问题并返回本次用量，供积分系统按实际成本扣分。"""
    hits = tools.tool_search_policy(deps, question)
    cfg = config or ModelConfig.from_env()

    if cfg.provider == "test":
        return _fallback(hits, "当前为离线演示模式（未配置模型），仅展示规则库检索结果"), {
            "tokens_in": 0,
            "tokens_out": 0,
            "cost_cny": 0.0,
            "status": "fallback",
        }

    try:
        started = datetime.now(timezone.utc)
        agent = build_qa_agent(cfg)
        result = agent.run_sync(
            question,
            deps=deps,
            timeout=settings.llm_timeout,
            retries=settings.llm_max_retries,
        )
        usage = result.usage()
        tokens_in = int(getattr(usage, "request_tokens", 0) or 0)
        tokens_out = int(getattr(usage, "response_tokens", 0) or 0)
        cost_cny = estimate_llm_cost(tokens_in, tokens_out)
        duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
        log_usage(
            kind="llm_qa",
            provider=cfg.provider,
            model=cfg.model_name,
            status="success",
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_cny=cost_cny,
            duration_ms=duration_ms,
            question=question,
            answer_summary=result.output.conclusion,
        )
        logger.info(
            "llm_qa model=%s tokens_in=%s tokens_out=%s",
            cfg.model_name,
            tokens_in,
            tokens_out,
        )
        return result.output, {
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_cny": cost_cny,
            "status": "success",
        }
    except Exception as exc:  # noqa: BLE001
        log_usage(
            kind="llm_qa",
            provider=cfg.provider,
            model=cfg.model_name,
            status="fail",
            question=question,
            error=str(exc),
        )
        return _fallback(hits, f"模型不可用：{exc}"), {
            "tokens_in": 0,
            "tokens_out": 0,
            "cost_cny": 0.0,
            "status": "fallback",
        }


def answer(deps: AgentDeps, question: str, config: ModelConfig | None = None) -> TaxAnswer:
    """向后兼容入口：只返回答案，不关心用量。"""
    result, _usage = answer_with_usage(deps, question, config)
    return result
