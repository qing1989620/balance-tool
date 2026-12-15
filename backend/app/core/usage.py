"""外部调用用量流水。

LLM、邮件、短信都会产生"资源消耗"，但这些消耗和业务审计不是一回事：
- 审计日志回答"谁做了什么"；
- 用量日志回答"花了多少、问题长什么样、模型表现如何"。
分开存，后期才能拿真实问答数据去做评估与建模。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select

from app.core.config import settings

logger = logging.getLogger("tax.usage")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def usage_tokens(usage: Any) -> tuple[int, int]:
    """从 pydantic-ai 的 Usage 对象取 (输入 tokens, 输出 tokens)。

    新版本字段叫 input_tokens / output_tokens；老版本叫 request_tokens /
    response_tokens。这里两边都兼容，避免再次出现"有调用但 tokens=0"。
    """
    tokens_in = getattr(usage, "input_tokens", None)
    if tokens_in is None:
        tokens_in = getattr(usage, "request_tokens", 0)
    tokens_out = getattr(usage, "output_tokens", None)
    if tokens_out is None:
        tokens_out = getattr(usage, "response_tokens", 0)
    return int(tokens_in or 0), int(tokens_out or 0)


def estimate_llm_cost(tokens_in: int, tokens_out: int) -> float:
    """按当前配置的单价估算一次 LLM 调用的人民币成本。"""
    return (
        tokens_in / 1_000_000 * settings.llm_cost_input_per_1m
        + tokens_out / 1_000_000 * settings.llm_cost_output_per_1m
    )


def log_usage(
    *,
    kind: str,
    provider: str = "",
    model: str = "",
    status: str = "success",
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_cny: float = 0.0,
    duration_ms: int = 0,
    question: str = "",
    answer_summary: str = "",
    error: str = "",
    user_id: str | None = None,
) -> None:
    """写一条用量日志。失败只记日志，不打断主链路。"""
    from app.core.db import SessionLocal  # noqa: PLC0415
    from app.models.user import UsageLog  # noqa: PLC0415

    try:
        with SessionLocal() as db:
            db.add(
                UsageLog(
                    kind=kind,
                    provider=provider,
                    model=model,
                    status=status,
                    tokens_in=max(0, int(tokens_in or 0)),
                    tokens_out=max(0, int(tokens_out or 0)),
                    cost_cny=max(0.0, float(cost_cny or 0.0)),
                    duration_ms=max(0, int(duration_ms or 0)),
                    question=(question or "")[:2000],
                    answer_summary=(answer_summary or "")[:2000],
                    error=(error or "")[:2000],
                    user_id=user_id,
                )
            )
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("写用量日志失败 kind=%s err=%s", kind, exc)


def usage_overview() -> dict[str, Any]:
    """管理后台用的汇总数据。这里只做统计，不做业务判断。"""
    from app.core.db import SessionLocal  # noqa: PLC0415
    from app.models.user import UsageLog  # noqa: PLC0415

    with SessionLocal() as db:
        rows = (
            db.execute(
                select(
                    UsageLog.kind,
                    func.count(UsageLog.id).label("calls"),
                    func.coalesce(func.sum(UsageLog.tokens_in), 0).label("tokens_in"),
                    func.coalesce(func.sum(UsageLog.tokens_out), 0).label("tokens_out"),
                    func.coalesce(func.sum(UsageLog.cost_cny), 0.0).label("cost_cny"),
                    func.coalesce(func.sum(UsageLog.duration_ms), 0).label("duration_ms"),
                    func.sum(UsageLog.status == "success").label("success"),
                    func.sum(UsageLog.status != "success").label("fail"),
                ).group_by(UsageLog.kind)
            )
            .all()
        )

        by_kind: dict[str, dict[str, Any]] = {}
        for row in rows:
            by_kind[row.kind] = {
                "calls": int(row.calls or 0),
                "success": int(row.success or 0),
                "fail": int(row.fail or 0),
                "tokens_in": int(row.tokens_in or 0),
                "tokens_out": int(row.tokens_out or 0),
                "cost_cny": round(float(row.cost_cny or 0.0), 4),
                "duration_ms": int(row.duration_ms or 0),
            }

        recent = db.execute(
            select(UsageLog).order_by(UsageLog.created_at.desc()).limit(20)
        ).scalars().all()

    return {
        "by_kind": by_kind,
        "recent": [
            {
                "id": row.id,
                "kind": row.kind,
                "provider": row.provider,
                "model": row.model,
                "status": row.status,
                "tokens_in": row.tokens_in,
                "tokens_out": row.tokens_out,
                "cost_cny": row.cost_cny,
                "duration_ms": row.duration_ms,
                "question": row.question,
                "answer_summary": row.answer_summary,
                "error": row.error,
                "created_at": row.created_at.isoformat(),
            }
            for row in recent
        ],
    }
