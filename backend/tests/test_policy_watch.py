"""政策原文自动检测测试。

不联网：把 fetch_signature 换成假函数，只验证比对与状态机逻辑。
"""

from __future__ import annotations

import json

import pytest

from engine import policy_watch


@pytest.fixture()
def isolated_state(tmp_path, monkeypatch):
    """把状态文件指到临时目录，不污染真实 data/。"""
    state_file = tmp_path / "policy_watch_state.json"
    monkeypatch.setattr(policy_watch, "STATE", state_file)
    return state_file


def fake_fetcher(sha_by_url: dict[str, str], chars: int = 1000):
    def _fake(url: str, timeout: int = 20):  # noqa: ARG001
        if url not in sha_by_url:
            raise RuntimeError("连接超时")
        return {
            "sha256_16": sha_by_url[url],
            "chars": chars,
            "fetched_at": "2026-12-06T00:00:00+00:00",
        }

    return _fake


def test_first_run_only_builds_snapshot(isolated_state, monkeypatch) -> None:
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    result = policy_watch.auto_check(urls={"d1": "u1"})

    assert result["first_run"] is True
    assert result["changed"] == []
    assert result["added"] == []
    assert json.loads(isolated_state.read_text("utf-8"))["items"]["d1"]["sha256_16"] == "aaa"


def test_second_run_detects_change(isolated_state, monkeypatch) -> None:
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    policy_watch.auto_check(urls={"d1": "u1"})

    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "bbb"}, chars=1200))
    result = policy_watch.auto_check(urls={"d1": "u1"})

    assert result["first_run"] is False
    assert len(result["changed"]) == 1
    assert result["changed"][0]["id"] == "d1"
    assert result["changed"][0]["char_delta"] == 200
    assert "1 处变化" in result["verdict"]


def test_unchanged_run_reports_no_alert(isolated_state, monkeypatch) -> None:
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    policy_watch.auto_check(urls={"d1": "u1"})
    result = policy_watch.auto_check(urls={"d1": "u1"})

    assert result["changed"] == []
    assert "无变化" in result["verdict"]
    assert policy_watch.auto_status()["has_alert"] is False


def test_fetch_error_keeps_previous_snapshot(isolated_state, monkeypatch) -> None:
    """抓取失败不能把上一份快照冲掉，否则下次会把旧文当成"新增"。"""
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    policy_watch.auto_check(urls={"d1": "u1"})

    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({}))
    result = policy_watch.auto_check(urls={"d1": "u1"})

    assert len(result["errors"]) == 1
    assert result["removed"] == []
    assert "保留上次快照" in result["verdict"]
    state = json.loads(isolated_state.read_text("utf-8"))
    assert state["items"]["d1"]["sha256_16"] == "aaa"

    # 再抓成功一次，应视为"变更"而不是"新增"（旧快照没有被冲掉）
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "ccc"}))
    again = policy_watch.auto_check(urls={"d1": "u1"})
    assert again["added"] == []
    assert len(again["changed"]) == 1
    assert again["changed"][0]["old_sha"] == "aaa"
    assert again["changed"][0]["new_sha"] == "ccc"


def test_history_capped(isolated_state, monkeypatch) -> None:
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    for _ in range(5):
        policy_watch.auto_check(urls={"d1": "u1"})
    state = json.loads(isolated_state.read_text("utf-8"))
    assert len(state["history"]) == 5
    assert policy_watch.auto_status()["last_run_at"] == state["last_run_at"]


def test_missing_url_is_an_error_not_a_crash(isolated_state, monkeypatch) -> None:
    monkeypatch.setattr(policy_watch, "fetch_signature", fake_fetcher({"u1": "aaa"}))
    result = policy_watch.auto_check(urls={"d1": "u1", "d2": ""})
    assert [e["id"] for e in result["errors"]] == ["d2"]
