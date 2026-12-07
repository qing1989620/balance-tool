"""审计证据链回归测试。

锁定：
1. 记录只存哈希/规则版本/span/引用，不落原始输入输出；
2. hash 链可验证，改一条就断链；
3. 导出结构包含 PROV 的核心实体/活动/关系；
4. 追加到磁盘后重新加载仍能验证。
"""

from __future__ import annotations

from pathlib import Path

from runtime.audit import (
    AuditChain,
    build_record,
    to_prov,
    verify_records,
)
from runtime.trace import Trace


def test_status_does_not_expose_server_path() -> None:
    """审计状态绝不能把服务器文件路径带回前端。"""
    from app.api.v1.audit import audit_status

    # 第一个参数是鉴权依赖，函数体不使用；直接调用时显式传 None，
    # 门禁本身由下面的接口级测试覆盖。
    response = audit_status(user=None)  # type: ignore[arg-type]
    assert "log_path" not in response
    assert "head" in response
    assert "records" in response


def test_audit_endpoints_require_login() -> None:
    """五个审计接口都必须登录后才能访问。

    只装配 audit 路由，不导入 app.main —— 否则会触发 init_db() 碰真实
    backend/data/app.db，测试不该有这种副作用。
    """
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.v1 import audit as audit_api

    probe = FastAPI()
    probe.include_router(audit_api.router, prefix="/api/v1")
    client = TestClient(probe)

    cases = [
        ("get", "/api/v1/audit/rules"),
        ("get", "/api/v1/audit/status"),
        ("get", "/api/v1/audit/chain"),
        ("post", "/api/v1/audit/verify"),
        ("post", "/api/v1/audit/export"),
    ]
    for method, path in cases:
        response = getattr(client, method)(path)
        assert response.status_code == 401, f"{method.upper()} {path} 未登录时应返回 401"

def make_record(tenant: str = "t1", action: str = "decision.full") -> dict:
    trace = Trace(tenant_id=tenant)
    with trace.span("engine.credit", "engine"):
        pass
    return build_record(
        tenant_id=tenant,
        action=action,
        input_payload={"name": "某制造企业", "new_excess_credit": 10_000_000},
        output_payload={
            "credit": {"policy_citations": ["信用办法第十二条"]},
            "refund": {"policy_citations": ["7号公告"]},
        },
        trace=trace,
    )


class TestAuditChain:
    def test_append_and_verify(self, tmp_path: Path) -> None:
        chain = AuditChain(path=tmp_path / "audit.jsonl")
        first = chain.append(make_record())
        second = chain.append(make_record())

        assert first["prev_hash"] == ""
        assert second["prev_hash"] == first["hash"]
        assert first["persisted"] is True
        assert verify_records([first, second])["valid"] is True

    def test_tamper_is_detected(self, tmp_path: Path) -> None:
        chain = AuditChain(path=tmp_path / "audit.jsonl")
        first = chain.append(make_record())
        second = chain.append(make_record())

        second["output_hash"] = "tampered"
        result = verify_records([first, second])
        assert result["valid"] is False
        assert any("hash 不匹配" in error["error"] for error in result["errors"])

    def test_prev_hash_break_is_detected(self, tmp_path: Path) -> None:
        chain = AuditChain(path=tmp_path / "audit.jsonl")
        first = chain.append(make_record())
        second = chain.append(make_record())

        second["prev_hash"] = "deadbeef"
        result = verify_records([first, second])
        assert result["valid"] is False
        assert any("prev_hash" in error["error"] for error in result["errors"])

    def test_reload_from_disk_keeps_chain(self, tmp_path: Path) -> None:
        path = tmp_path / "audit.jsonl"
        first_chain = AuditChain(path=path)
        first_chain.append(make_record())
        first_chain.append(make_record())

        second_chain = AuditChain(path=path)
        third = second_chain.append(make_record())
        records = second_chain.records()
        assert len(records) == 3
        assert third["prev_hash"] == records[1]["hash"]
        assert verify_records(records)["valid"] is True

    def test_memory_chain_without_file(self) -> None:
        chain = AuditChain(path=None)
        chain.append(make_record())
        chain.append(make_record())
        assert len(chain.records()) == 2
        assert verify_records(chain.records())["valid"] is True


class TestAuditPayload:
    def test_no_raw_input_or_output_is_stored(self) -> None:
        record = make_record()
        assert "name" not in record
        assert "input_payload" not in record
        assert "output_payload" not in record
        assert len(record["input_hash"]) == 64
        assert len(record["output_hash"]) == 64
        assert len(record["rule_versions"]) == 4
        assert record["citations"] == ["7号公告", "信用办法第十二条"]

    def test_spans_do_not_include_attributes(self) -> None:
        record = make_record()
        assert record["spans"]
        assert all("attributes" not in span for span in record["spans"])
        assert record["spans"][0]["name"] == "engine.credit"

    def test_prov_export_has_core_entities(self) -> None:
        record = make_record()
        record.update({"prev_hash": "", "hash": "abc"})
        prov = to_prov(record)
        assert "prov" in prov["prefix"]
        assert any(item.startswith("tax:record/") for item in prov["entity"])
        assert any(item.startswith("tax:calculation/") for item in prov["activity"])
        assert "tax:engine" in prov["agent"]
        assert prov["used"]
