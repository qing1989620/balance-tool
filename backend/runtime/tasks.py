"""任务状态与检查点。

对应"记忆与状态"的工程要求：长时间运行的任务不能因为进程重启
就丢掉已完成的工作。这里用 JSON 文件做最小可用的持久化，
后续可替换为 SQLite / Redis，接口保持不变。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass
class TaskState:
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    kind: str = ""
    status: TaskStatus = TaskStatus.PENDING
    step: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


class TaskStore:
    """最小可用的任务存储，按 task_id 落盘。"""

    def __init__(self, directory: str | Path = "runtime/tasks"):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, task_id: str) -> Path:
        return self.dir / f"{task_id}.json"

    def save(self, state: TaskState) -> Path:
        state.updated_at = datetime.now().isoformat(timespec="seconds")
        p = self._path(state.task_id)
        p.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return p

    def load(self, task_id: str) -> TaskState | None:
        p = self._path(task_id)
        if not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        data["status"] = TaskStatus(data["status"])
        return TaskState(**data)

    def checkpoint(self, state: TaskState, step: str, result: dict[str, Any] | None = None) -> TaskState:
        """记录一个已完成步骤，失败重试时可从此处恢复。"""
        state.step = step
        state.status = TaskStatus.RUNNING
        if result:
            state.result.update(result)
        self.save(state)
        return state
