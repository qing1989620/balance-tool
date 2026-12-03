"""可观测性：轻量 Trace。

没有完整 Trace，就无法判断失败到底发生在模型推理、工具接口、权限
还是上下文管理。这里记录最小但足够的字段，可导出为 JSON 供回放。
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class Span:
    name: str
    kind: str  # agent | tool | engine | permission
    started_at: float
    ended_at: float = 0.0
    status: str = "ok"  # ok | error | blocked
    attributes: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    @property
    def duration_ms(self) -> float:
        return round((self.ended_at - self.started_at) * 1000, 2) if self.ended_at else 0.0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["duration_ms"] = self.duration_ms
        d.pop("started_at", None)
        d.pop("ended_at", None)
        return d


@dataclass
class Trace:
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    tenant_id: str = ""
    spans: list[Span] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def span(self, name: str, kind: str = "tool", **attrs: Any) -> "_SpanCtx":
        return _SpanCtx(self, name, kind, attrs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "tenant_id": self.tenant_id,
            "created_at": self.created_at,
            "spans": [s.to_dict() for s in self.spans],
        }

    def save(self, directory: str | Path = "runtime/traces") -> Path:
        d = Path(directory)
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{self.trace_id}.json"
        p.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return p


class _SpanCtx:
    def __init__(self, trace: Trace, name: str, kind: str, attrs: dict[str, Any]):
        self.trace = trace
        self.span = Span(name=name, kind=kind, started_at=time.perf_counter(), attributes=attrs)

    def __enter__(self) -> Span:
        return self.span

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.span.ended_at = time.perf_counter()
        if exc is not None:
            self.span.status = "error"
            self.span.error = f"{exc_type.__name__}: {exc}"
        self.trace.spans.append(self.span)
        return False
