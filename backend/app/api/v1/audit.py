"""审计证据链接口。

只暴露哈希、规则版本、span 与引用；不暴露原始涉税输入/输出。

五个接口统一要求登录（`CurrentUser`）：审计链虽然只有哈希、没有原始涉税数据，
但它暴露的是"某租户何时跑过什么计算"，属于运营信息，不该匿名可读。
之前裸奔的写法让任何访客都能拉走整条链。

- `GET /audit/rules` —— 当前四份规则集版本与校验和
- `GET /audit/status` —— 链长度、链头、完整性
- `GET /audit/chain?limit=20` —— 最近 N 条记录（哈希级）
- `POST /audit/verify` —— 验证外部导出的记录链
- `POST /audit/export` —— 把一条记录导出为 PROV-JSON 风格结构
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from app.api.auth_deps import CurrentUser
from engine.rules import rule_versions
from runtime.audit import default_chain, to_prov, verify_records

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/rules")
def audit_rules(user: CurrentUser) -> list[dict[str, Any]]:
    return rule_versions()


@router.get("/status")
def audit_status(user: CurrentUser) -> dict[str, Any]:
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
def audit_chain(user: CurrentUser, limit: int = 20) -> list[dict[str, Any]]:
    return default_chain().records(limit=max(1, min(200, int(limit))))


@router.post("/verify")
def audit_verify(payload: dict[str, Any], user: CurrentUser) -> dict[str, Any]:
    records = payload.get("records")
    if not isinstance(records, list):
        raise HTTPException(status_code=400, detail="records 必须是数组")
    return verify_records([item for item in records if isinstance(item, dict)])


@router.post("/export")
def audit_export(payload: dict[str, Any], user: CurrentUser) -> dict[str, Any]:
    record = payload.get("record", payload)
    if not isinstance(record, dict) or not record.get("record_id"):
        raise HTTPException(status_code=400, detail="缺少 record（需含 record_id）")
    return {"record": record, "prov": to_prov(record)}
