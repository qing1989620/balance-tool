"""审计证据链接口。

只暴露哈希、规则版本、span 与引用；不暴露原始涉税输入/输出。

- `GET /audit/rules` —— 当前四份规则集版本与校验和
- `GET /audit/status` —— 链长度、链头、完整性
- `GET /audit/chain?limit=20` —— 最近 N 条记录（哈希级）
- `POST /audit/verify` —— 验证外部导出的记录链
- `POST /audit/export` —— 把一条记录导出为 PROV-JSON 风格结构
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from engine.rules import rule_versions
from runtime.audit import default_chain, to_prov, verify_records

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/rules")
def audit_rules() -> list[dict[str, Any]]:
    return rule_versions()


@router.get("/status")
def audit_status() -> dict[str, Any]:
    """审计状态。只暴露哈希与完整性，不暴露服务器文件路径。"""
    chain = default_chain()
    records = chain.records()
    verification = verify_records(records)
    return {
        "records": len(records),
        "head": chain.last_hash(),
        "valid": verification["valid"],
        "errors": verification["errors"][-5:],
    }


@router.get("/chain")
def audit_chain(limit: int = 20) -> list[dict[str, Any]]:
    return default_chain().records(limit=max(1, min(200, int(limit))))


@router.post("/verify")
def audit_verify(payload: dict[str, Any]) -> dict[str, Any]:
    records = payload.get("records")
    if not isinstance(records, list):
        raise HTTPException(status_code=400, detail="records 必须是数组")
    return verify_records([item for item in records if isinstance(item, dict)])


@router.post("/export")
def audit_export(payload: dict[str, Any]) -> dict[str, Any]:
    record = payload.get("record", payload)
    if not isinstance(record, dict) or not record.get("record_id"):
        raise HTTPException(status_code=400, detail="缺少 record（需含 record_id）")
    return {"record": record, "prov": to_prov(record)}
