"""Exercise the model boundary without credentials, network or production side effects."""
import pytest
from fastapi import HTTPException

from app.api.v1 import ops_agent as agent


def call(name, args="{}"):
    return {"tool_calls": [{"id": "call_1", "type": "function",
                            "function": {"name": name, "arguments": args}}]}


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(agent, "configured", lambda: True)
    agent.clear("operator")
    state = {"grant": {"level": "read"}, "catalogue": [
        dict(id="backup", name="备份", description="测试备份", level="platform"),
        dict(id="reload", name="重载", description="测试重载", level="host")],
        "recent": [{"actor": "confidential"}]}
    writes = []

    def bridge(path, actor, **body):
        if path == "state":
            return state
        if path == "inspect":
            return {"swapUsedKiB": 123}
        assert path == "chat"
        writes.append(body)
        return {"status": "pending"}

    return state, writes, bridge


def test_multi_turn(setup, monkeypatch):
    _, writes, bridge = setup
    messages = []
    replies = iter([call("inspect"), {"content": "已查内存"}, {"content": "这是第二轮"}])

    def ask(turns, tools):
        messages.append(list(turns))
        return next(replies)

    monkeypatch.setattr(agent, "_ask", ask)
    assert agent.respond("operator", "内存情况", bridge)["tools"] == ["inspect"]
    assert "123" in messages[1][-1]["content"] and "confidential" not in str(messages)
    assert agent.respond("operator", "具体呢", bridge)["text"] == "这是第二轮"
    assert messages[2][2] == {"role": "assistant", "content": "已查内存"}
    assert not writes


def test_lower_scope_never_queues(setup, monkeypatch):
    state, writes, bridge = setup
    monkeypatch.setattr(agent, "_ask", lambda *_: call("reload"))
    for level in ("read", "platform"):
        state["grant"]["level"] = level
        assert agent.respond("operator", "重载", bridge)["required"] == "host"
        assert not writes
    state["grant"]["level"] = "host"
    assert agent.respond("operator", "重载", bridge)["status"] == "pending"
    assert writes == [{"message": "/reload"}]


@pytest.mark.parametrize("name,args", [("scope", "{}"), ("backup", '{"level":"host"}'), ("decide", "{}")])
def test_model_cannot_change_permissions_or_approve(setup, monkeypatch, name, args):
    state, writes, bridge = setup
    state["grant"]["level"] = "host"
    monkeypatch.setattr(agent, "_ask", lambda *_: call(name, args))
    with pytest.raises(HTTPException):
        agent.respond("operator", "操作", bridge)
    assert not writes


def test_credential_guard(setup, monkeypatch):
    _, _, bridge = setup
    monkeypatch.setattr(agent, "_ask", lambda *_: pytest.fail("should not call model"))
    with pytest.raises(HTTPException) as exc:
        agent.respond("operator", "密码是示例", bridge)
    assert exc.value.status_code == 400
