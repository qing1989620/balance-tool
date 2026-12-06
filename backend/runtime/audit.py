"""可审计证据链：输入哈希 → 规则版本 → 引擎 span → 输出哈希 → 前序哈希。

为什么需要：
- 用户看到的每个数字都应当能回答“依据哪一版规则、由哪个引擎函数、在什么 trace
  下算出来”；
- 只存 trace 不够：trace 可以被重写，审计需要**前序哈希链**，改一条就断链；
- 只存结果也不够：没有规则校验和，无法证明当时用的是哪一版口径。

存储边界（刻意的）：
- 只存 input_hash / output_hash，不存原始档案与原始结果，避免把真实涉税数据
  写进审计文件；
- 规则版本只存 name/version/checksum/生效区间，不存整份规则；
- PROV 导出是 W3C PROV-JSON 风格的结构，不是法律意义上的电子签名；
  需要不可否认时再接 Sigstore / 可信时间戳。
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from engine.rules import rule_versions

AUDIT_SCHEMA = "tax-audit/v1"
_ENGINE_VERSION = os.getenv("APP_VERSION", "0.2.0")
_DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "audit_chain.jsonl"


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_hex(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _record_hash(payload: Mapping[str, Any], prev_hash: str) -> str:
    base = {key: value for key, value in payload.items() if key not in {"hash", "persisted"}}
    base["prev_hash"] = prev_hash
    return hashlib.sha256(canonical_json(base).encode("utf-8")).hexdigest()


def _spans_of(trace: Any) -> list[dict[str, Any]]:
    """只保留审计需要的 span 字段，丢掉 attributes（可能含企业名等上下文）。"""
    if trace is None:
        return []
    raw = trace.to_dict() if hasattr(trace, "to_dict") else trace
    spans = raw.get("spans", []) if isinstance(raw, dict) else []
    return [
        {
            "name": span.get("name", ""),
            "kind": span.get("kind", ""),
            "duration_ms": span.get("duration_ms", 0),
            "status": span.get("status", ""),
            "error": span.get("error", ""),
        }
        for span in spans
    ]


def _citations_of(output: Mapping[str, Any]) -> list[str]:
    citations: set[str] = set()
    for key in ("credit", "refund", "decision"):
        block = output.get(key) or {}
        if isinstance(block, dict):
            citations.update(str(item) for item in block.get("policy_citations", []) or [])
    return sorted(citations)


def build_record(
    tenant_id: str,
    action: str,
    input_payload: Mapping[str, Any],
    output_payload: Mapping[str, Any],
    trace: Any = None,
    engine_version: str = _ENGINE_VERSION,
) -> dict[str, Any]:
    """构造一条尚未入链的审计记录（不含 prev_hash/hash）。"""
    return {
        "schema": AUDIT_SCHEMA,
        "record_id": uuid.uuid4().hex,
        "created_at": _now(),
        "tenant_id": tenant_id,
        "action": action,
        "engine_version": engine_version,
        "input_hash": sha256_hex(input_payload),
        "output_hash": sha256_hex(output_payload),
        "rule_versions": rule_versions(),
        "spans": _spans_of(trace),
        "citations": _citations_of(output_payload),
    }


@dataclass
class AuditChain:
    """JSONL 审计链；path=None 时只存在内存里（测试用）。

    单进程单 worker 下足够；多 worker 需要换成数据库/集中日志或文件锁。
    """

    path: Path | None = _DEFAULT_PATH
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)
    _memory: list[dict[str, Any]] = field(default_factory=list, repr=False, compare=False)

    def _read_records(self) -> list[dict[str, Any]]:
        if self.path is None:
            return list(self._memory)
        if not self.path.exists():
            return []
        rows: list[dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
        return rows

    def records(self, limit: int | None = None) -> list[dict[str, Any]]:
        rows = self._read_records()
        return rows[-limit:] if limit else rows

    def last_hash(self) -> str:
        rows = self._read_records()
        return str(rows[-1]["hash"]) if rows else ""

    def append(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """把 build_record 的结果接到链尾，返回带 prev_hash/hash/persisted 的记录。"""
        with self._lock:
            prev_hash = self.last_hash()
            record = dict(payload)
            record["prev_hash"] = prev_hash
            record["hash"] = _record_hash(record, prev_hash)
            record["persisted"] = True
            if self.path is None:
                self._memory.append(record)
                return record
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
            except OSError:
                # 审计写入失败不应把业务计算打挂；明确标记 persisted=False，
                # 调用方/接口可以提示“本次审计未落盘”。
                record["persisted"] = False
            return record


def verify_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """验证 hash 链；返回 valid/errors/head。"""
    errors: list[dict[str, Any]] = []
    prev = ""
    for index, record in enumerate(records):
        expected_prev = record.get("prev_hash", "")
        if expected_prev != prev:
            errors.append(
                {
                    "index": index,
                    "record_id": record.get("record_id"),
                    "error": f"prev_hash 不匹配：期望 {prev!r}，实际 {expected_prev!r}",
                }
            )
        expected_hash = _record_hash(record, expected_prev)
        if record.get("hash") != expected_hash:
            errors.append(
                {
                    "index": index,
                    "record_id": record.get("record_id"),
                    "error": "hash 不匹配，记录可能被修改",
                }
            )
        prev = str(record.get("hash", ""))
    return {
        "valid": not errors,
        "records": len(records),
        "head": prev,
        "errors": errors,
    }


def to_prov(record: Mapping[str, Any]) -> dict[str, Any]:
    """导出 W3C PROV-JSON 风格的结构；不是签名，只是结构化溯源。"""
    rid = str(record.get("record_id", ""))
    record_entity = f"tax:record/{rid}"
    input_entity = f"tax:input/{record.get('input_hash', '')}"
    output_entity = f"tax:output/{record.get('output_hash', '')}"
    rule_fingerprint = sha256_hex(record.get("rule_versions", []))[:16]
    rules_entity = f"tax:rules/{rule_fingerprint}"
    activity = f"tax:calculation/{rid}"
    agent = "tax:engine"

    return {
        "prefix": {
            "prov": "http://www.w3.org/ns/prov#",
            "tax": "https://fruitscope.cn/ns/tax-audit#",
        },
        "entity": {
            record_entity: {
                "prov:type": "tax:DecisionAudit",
                "prov:generatedAtTime": record.get("created_at"),
                "tax:schema": record.get("schema"),
                "tax:action": record.get("action"),
                "tax:tenant": record.get("tenant_id"),
                "tax:inputHash": record.get("input_hash"),
                "tax:outputHash": record.get("output_hash"),
                "tax:prevHash": record.get("prev_hash"),
                "tax:hash": record.get("hash"),
            },
            input_entity: {"prov:type": "tax:InputDigest", "tax:hash": record.get("input_hash")},
            output_entity: {"prov:type": "tax:OutputDigest", "tax:hash": record.get("output_hash")},
            rules_entity: {
                "prov:type": "tax:RuleVersionSet",
                "tax:versions": record.get("rule_versions", []),
            },
        },
        "activity": {
            activity: {
                "prov:type": "tax:DeterministicCalculation",
                "prov:startTime": record.get("created_at"),
                "prov:endTime": record.get("created_at"),
                "tax:engineVersion": record.get("engine_version"),
                "tax:spans": record.get("spans", []),
            }
        },
        "agent": {
            agent: {
                "prov:type": "tax:DeterministicEngine",
                "tax:engineVersion": record.get("engine_version"),
            }
        },
        "wasGeneratedBy": {
            record_entity: {"prov:entity": record_entity, "prov:activity": activity}
        },
        "used": {
            activity: [
                {"prov:activity": activity, "prov:entity": input_entity},
                {"prov:activity": activity, "prov:entity": rules_entity},
            ]
        },
        "wasAssociatedWith": {
            activity: {"prov:activity": activity, "prov:agent": agent}
        },
        "wasDerivedFrom": {
            record_entity: {"prov:generatedEntity": record_entity, "prov:usedEntity": output_entity}
        },
    }


_DEFAULT_CHAIN = AuditChain(path=Path(os.getenv("AUDIT_LOG_PATH", str(_DEFAULT_PATH))))


def append_decision(
    tenant_id: str,
    action: str,
    input_payload: Mapping[str, Any],
    output_payload: Mapping[str, Any],
    trace: Any = None,
) -> dict[str, Any]:
    payload = build_record(
        tenant_id=tenant_id,
        action=action,
        input_payload=input_payload,
        output_payload=output_payload,
        trace=trace,
    )
    return _DEFAULT_CHAIN.append(payload)


def default_chain() -> AuditChain:
    return _DEFAULT_CHAIN
