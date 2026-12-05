"""税务政策问答 Agent。

单 Agent 直连，不引入子 Agent——因为问答是一次检索+一次生成，
没有需要动态调度的分支。这正是"能确定性完成就不要多 Agent"的实践。
"""

from __future__ import annotations

from typing import Any

from pydantic_ai import RunContext

import logging

from agents import tools
from agents.base import ModelConfig, build_agent
from agents.deps import AgentDeps
from agents.instructions import tax_qa as qa_instructions
from agents.outputs.tax_qa import Citation, TaxAnswer
from app.core.config import settings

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


def answer(deps: AgentDeps, question: str, config: ModelConfig | None = None) -> TaxAnswer:
    """回答问题。

    离线模式（provider=test）不使用 TestModel 伪造回答，直接返回真实检索结果；
    真实模型不可用时同样降级，保证输出始终有据可查。
    """
    hits = tools.tool_search_policy(deps, question)
    cfg = config or ModelConfig.from_env()

    if cfg.provider == "test":
        return _fallback(hits, "当前为离线演示模式（未配置模型），仅展示规则库检索结果")

    try:
        agent = build_qa_agent(cfg)
        result = agent.run_sync(
            question,
            deps=deps,
            timeout=settings.llm_timeout,
            retries=settings.llm_max_retries,
        )
        usage = result.usage()
        logger.info(
            "llm_qa model=%s tokens_in=%s tokens_out=%s",
            cfg.model_name,
            getattr(usage, "request_tokens", None),
            getattr(usage, "response_tokens", None),
        )
        return result.output
    except Exception as exc:  # noqa: BLE001
        return _fallback(hits, f"模型不可用：{exc}")
