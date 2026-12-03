"""Agent 工厂：按租户/场景构建 Agent 实例。

设计取舍（对应"Orchestration"一节）：
- 不为每个功能造一个 Agent。只有两个场景需要模型：政策问答、结果解释。
- 测算主链路是确定性 Workflow，模型不参与；因此没有 API Key 也能完整运行。
- 模型可替换：deepseek / openai / test（离线）。租户级配置留接口，暂不实现路由。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

from agents.deps import AgentDeps


@dataclass(frozen=True)
class ModelConfig:
    provider: str = "test"          # test | deepseek | openai
    model_name: str = "deepseek-chat"
    base_url: str = ""

    @classmethod
    def from_env(cls) -> "ModelConfig":
        provider = os.getenv("TAX_AGENT_PROVIDER", "test").strip().lower()
        if provider == "deepseek":
            return cls(
                provider="deepseek",
                model_name=os.getenv("TAX_AGENT_MODEL", "deepseek-chat"),
                base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            )
        if provider == "openai":
            return cls(
                provider="openai",
                model_name=os.getenv("TAX_AGENT_MODEL", "gpt-4o-mini"),
                base_url=os.getenv("OPENAI_BASE_URL", ""),
            )
        return cls(provider="test", model_name="test")


def build_model(config: ModelConfig) -> Any:
    """构建模型实例。离线模式返回 TestModel，保证无网络也能跑通链路。"""
    if config.provider == "test":
        return TestModel()

    if config.provider == "deepseek":
        from pydantic_ai.models.openai import OpenAIChatModel  # noqa: PLC0415
        from pydantic_ai.providers.openai import OpenAIProvider  # noqa: PLC0415

        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError("DEEPSEEK_API_KEY 未配置，无法使用真实模型；可设 TAX_AGENT_PROVIDER=test 离线运行")
        provider = OpenAIProvider(base_url=config.base_url, api_key=api_key)
        return OpenAIChatModel(config.model_name, provider=provider)

    if config.provider == "openai":
        from pydantic_ai.models.openai import OpenAIChatModel  # noqa: PLC0415
        from pydantic_ai.providers.openai import OpenAIProvider  # noqa: PLC0415

        api_key = os.getenv("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY 未配置，无法使用真实模型")
        kwargs = {"api_key": api_key}
        if config.base_url:
            kwargs["base_url"] = config.base_url
        provider = OpenAIProvider(**kwargs)
        return OpenAIChatModel(config.model_name, provider=provider)

    raise ValueError(f"unknown provider: {config.provider}")


def build_agent(
    *,
    output_type: Any,
    instructions: str,
    config: ModelConfig | None = None,
    name: str = "tax_agent",
    tools: list[Any] | None = None,
) -> Agent[AgentDeps, Any]:
    """统一装配入口。所有 Agent 都从这里构建，便于集中加拦截与埋点。"""
    cfg = config or ModelConfig.from_env()
    return Agent(
        build_model(cfg),
        output_type=output_type,
        instructions=instructions,
        deps_type=AgentDeps,
        name=name,
        retries=2,
        tools=tools or [],
    )
