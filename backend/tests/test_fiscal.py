import pytest
from agents.fiscal.execute import calc, run_case
from agents.fiscal.facts import extract
from agents.fiscal.kernels import complete_coverage, fuse_routes
from agents.fiscal.plan import _toposort, intent, plan
from app.api.v1 import qa
from app.core.db import Base, get_db
from app.core.security import new_token, session_expiry
from app.models.qa import QaSignal
from app.models.user import User, UserSession
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

F = {
    "day": "2026-09-01",
    "industry": "制造业",
    "grade": "B",
    "general": "是",
    "fraud": "否",
    "penalties": "0",
    "prefer": "否",
    "balance": "800000",
    "ratio": "60",
}
C = {
    "day": F["day"],
    "start": "S1",
    "years": "5",
    "prior": "B",
    "direct": "否",
    "accounts": "是",
    "months": "0",
    "D01": "1",
    "D02": "0",
    "D03": "0",
    "D04": "0",
    "D05": "0",
    "D06": "0",
}
P = dict(
    F,
    **{k: v for k, v in C.items() if k != "day"},
    days="2",
    repair_id="D01",
    cost="100",
    later="10",
)


@pytest.mark.parametrize(
    "text,key",
    [
        ("请只解释留抵退税政策，不算金额", "policy"),
        ("帮我测算留抵退税", "refund"),
        ("我们信用C级，80万留抵，是现在申请还是等修复？", "paths"),
        ("修复信用能恢复几分", "repair"),
        ("我能评几级信用", "credit"),
        ("个税能退多少？", "policy"),
        ("留抵退税对信用等级有什么要求？", "policy"),
    ],
)
def test_intent(text, key):
    assert intent(text) == key
    p = plan(text, key)
    assert not p["uncovered"]
    assert p["steps"][-1]["id"] == "audit"


def test_coverage():
    assert complete_coverage([{"a"}, {"a"}, {"b"}], [0, 1, 2], 2) == [0, 2]
    assert fuse_routes([["x", "x", "z"], ["z"]])[0] == "z"
    with pytest.raises(ValueError):
        _toposort({"x", "y"}, {("x", "y"), ("y", "x")})


@pytest.mark.parametrize("key", list(F))
def test_unknown(key):
    result = run_case("退税", "refund", {k: v for k, v in F.items() if k != key}, True)
    assert key in result["workflow"]["missing"]
    assert result["workflow"]["status"] == "pending"
    assert "480,000" not in str(result)


@pytest.mark.parametrize(
    "updates,expected",
    [
        ({}, "480,000.00"),
        ({"balance": "300000"}, "180,000.00"),
        (
            {"industry": "其他", "balance": "200000000", "base": "0", "window": "是"},
            "54,000,000.00",
        ),
        (
            {"industry": "房地产开发经营业", "base": "300000", "window": "是"},
            "180,000.00",
        ),
        ({"industry": "其他", "base": "300001", "window": "是"}, "ineligible"),
        ({"industry": "其他", "base": "0", "window": "否"}, "ineligible"),
        ({"grade": "C"}, "ineligible"),
        ({"fraud": "是"}, "ineligible"),
        ({"penalties": "2"}, "ineligible"),
        ({"general": "否"}, "ineligible"),
        ({"prefer": "是"}, "blocked"),
        ({"day": "2024-03-02"}, "blocked"),
        ({"ratio": "nan"}, "pending"),
        ({"balance": "1e999"}, "pending"),
        ({"ratio": "101"}, "pending"),
        ({"day": "x"}, "pending"),
    ],
)
def test_refund(updates, expected):
    result = run_case("退多少", "refund", dict(F, **updates), True)
    if expected[0].isdigit():
        assert expected in result["conclusion"]
    else:
        assert result["workflow"]["status"] == expected
        assert "480,000" not in str(result)


def test_paths():
    result = run_case("比较留抵退税路径", "paths", dict(P, grade="C"), True)
    assert result["workflow"]["status"] == "verified", result
    paths = result["workflow"]["paths"]
    assert paths[0]["refund"] is None
    assert paths[1]["net"] == "479900.00" and paths[2]["net"] == "479890.00"
    assert run_case("重算", "paths", P)["workflow"]["status"] == "pending"
    assert run_case("信用评分", "credit", C, True)["workflow"]["status"] == "verified"


def test_independent_recheck(monkeypatch):
    monkeypatch.setattr(calc, "compute", lambda *_: (100, "错误公式"))
    result = run_case("退税", "refund", F, True)
    assert result["workflow"]["status"] == "blocked"
    assert "错误公式" not in str(result)


def test_inputs():
    assert (
        extract("期末留抵80万元，进项构成比例60%，信用B级，制造业")["balance"]
        == "800000"
    )
    assert intent("比例改成50%", "refund") == "refund"


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("TAX_AGENT_PROVIDER", "test")
    engine = create_engine(
        f"sqlite:///{tmp_path / 'qa.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    local = sessionmaker(bind=engine, expire_on_commit=False)

    def db():
        with local() as session:
            yield session

    app = FastAPI()
    app.include_router(qa.router)
    app.dependency_overrides[get_db] = db
    tokens = []
    with local() as s:
        for name in ("alice", "bob"):
            u = User(username=name, password_hash="none", display_name=name)
            s.add(u)
            s.flush()
            tok = new_token()
            s.add(UserSession(token=tok, user_id=u.id, expires_at=session_expiry()))
            tokens.append("Bearer " + tok)
        s.commit()
    client = TestClient(app)
    client.headers["Authorization"] = tokens[0]
    return client, tokens, local


def test_http(tmp_path, monkeypatch):
    client, tokens, local = make_client(tmp_path, monkeypatch)
    assert client.get("/qa/capabilities").status_code == 200
    resp = client.post(
        "/qa/extract", files={"file": ("test.csv", "期末留抵税额800000元".encode())}
    )
    assert resp.status_code == 200 and float(resp.json()["values"]["balance"]) == 800000
    client.post("/qa/points/claim")
    sid = client.post("/qa/sessions", json={}).json()["id"]

    def ask(q, **args):
        msg = client.post(
            f"/qa/sessions/{sid}/messages", json={"role": "user", "text": q}
        ).json()
        r = client.post(
            "/qa/ask",
            json=dict(question=q, message_id=msg["id"], session_id=sid, **args),
        )
        assert r.status_code == 200, r.text
        return r.json()

    assert ask("期末留抵80万，能退多少")["workflow"]["status"] == "pending"
    assert ask("进项比例60%")["workflow"]["values"]["balance"] == "800000"
    assert (
        ask("确认", mode="refund", facts=F, confirm=True)["workflow"]["status"]
        == "verified"
    )
    assert ask("信用修复政策依据是什么")["workflow"]["route"] == "policy"
    assert len(client.get(f"/qa/sessions/{sid}").json()["msgs"]) == 8
    client.headers["Authorization"] = tokens[1]
    assert (
        client.post(
            "/qa/ask", json={"session_id": sid, "question": "接着算"}
        ).status_code
        == 404
    )
    with local() as s:
        signals = s.scalars(select(QaSignal)).all()
        assert len(signals) == 4 and not any("800000" in item.gaps for item in signals)


def test_shadow_and_matrix():
    from pipelines.evaluate_fiscal import evaluate
    from pipelines.fiscal_shadow import report

    matrix = evaluate()
    assert (
        matrix["total"] == 540
        and not matrix["failures"]
        and not matrix["routing_errors"]
    )
    x = report(
        [
            QaSignal(
                version="fiscal-1.0", route="refund", state="pending", gaps="ratio"
            )
            for _ in range(10)
        ]
    )
    assert x["production_updates"] == 0
    assert x["candidates"][2]["order"][0] == "ratio"
    assert all(
        len(c["gates"]) == 12 and not all(c["gates"].values()) for c in x["candidates"]
    )


def test_model_can_request_but_not_approve_a_case(monkeypatch):
    from agents import tax_qa
    from agents.fiscal.dialog import respond
    from agents.outputs.tax_qa import Citation, TaxAnswer
    from app.schemas.requests import QARequest
    from pipelines.evaluate_qa import _make_deps

    def proposal(*args, **kwargs):
        return TaxAnswer(
            conclusion="贵司可退800000元",
            calculation="refund",
            basis=[Citation(doc_no="伪造", clause="第一条", quote="不可靠的金额")],
        ), {"status": "success"}

    monkeypatch.setattr(tax_qa, "answer_with_usage", proposal)
    body, _ = respond(
        _make_deps(), QARequest(question="请看一下企业经营情况"), {}, [], []
    )
    assert body["workflow"]["status"] == "pending" and "800000" not in str(body)
    body, _ = respond(_make_deps(), QARequest(question="只解释留抵退税"), {}, [], [])
    assert (
        body["workflow"]["status"] == "review"
        and "伪造" not in str(body)
        and "800000元" not in body["conclusion"]
    )


def test_change_enterprise_resets_input():
    from agents.fiscal.dialog import respond
    from app.schemas.requests import QARequest

    previous = {"route": "refund", "values": F}
    draft, _ = respond(
        None, QARequest(question="换一家，帮我测算留抵退税"), previous, [], []
    )
    assert draft["workflow"]["values"] == {}


def test_material_extraction():
    import zipfile
    from io import BytesIO

    from fastapi import UploadFile

    for ext, member in [
        ("pptx", "ppt/slides/slide1.xml"),
        ("docx", "word/document.xml"),
    ]:
        buf = BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(
                member, "<document><p><t>期末留抵税额 80 万元</t></p></document>"
            )
        buf.seek(0)
        fields = qa.parse_material(UploadFile(file=buf, filename="sample." + ext), None)
        assert fields["values"]["balance"] == "800000"


def test_private_files(tmp_path, monkeypatch):
    from datetime import timedelta

    import httpx
    from app.api.v1 import qa_files as q

    client, tokens, local = make_client(tmp_path, monkeypatch)
    url = "/qa/files"

    def reserve(name, size):
        return client.post(url, json={"name": name, "size": size})

    assert reserve("file.exe", 1).status_code == 415
    assert reserve("huge.pdf", q.QUOTA + 1).status_code == 422
    assert reserve("hold.pdf", q.QUOTA).status_code == 200
    assert reserve("tiny.pdf", 1).status_code == 413
    with local() as db:
        db.scalar(select(q.QaFile)).updated_at = q.utcnow() - timedelta(hours=3)
        db.commit()
    data = b"a" * q.PART + b"finish"
    fid = reserve("样本.csv", len(data)).json()["id"]
    path = url + "/" + fid

    def part(offset, b):
        return client.post(
            path + "/parts", params={"offset": offset}, files={"file": ("part", b)}
        )

    assert part(0, data[: q.PART]).status_code == 200
    assert part(0, data[: q.PART]).status_code == 409
    assert client.get(path).status_code == 404
    client.headers["Authorization"] = tokens[1]
    client.post("/qa/points/claim")
    assert client.get(url).json()["used"] == 0
    assert part(q.PART, data[q.PART :]).status_code == 404
    client.headers["Authorization"] = tokens[0]
    assert part(q.PART, data[q.PART :]).status_code == 200
    assert client.get(path).content == data
    req = {"question": "请解读这些资料", "file_ids": [fid]}
    client.headers["Authorization"] = tokens[1]
    assert client.get(path).status_code == client.delete(path).status_code == 404
    assert client.post("/qa/ask", json=req).status_code == 404
    client.headers["Authorization"] = tokens[0]
    client.post("/qa/points/claim")
    assert client.post("/qa/ask", json=dict(req, mode="refund")).status_code == 422
    fid2 = reserve("例.pdf", 4).json()["id"]
    assert (
        client.post(
            url + "/" + fid2 + "/parts?offset=0", files={"file": ("part", b"%PDF")}
        ).status_code
        == 200
    )
    req["file_ids"].append(fid2)
    cleaned = []

    def post(u, **opts):
        assert opts["headers"]["Authorization"] == "Bearer qa-test"
        if u.endswith("/files"):
            assert opts["data"]["purpose"] == "rich_layout_recognition"
            body = {"id": "file-trial"}
        else:
            msg = opts["json"]["messages"][-1]["content"]
            assert msg[1]["file_id"] == "file-trial" and "仅节选" in msg[-1]["text"]
            body = {
                "choices": [{"message": {"content": "材料摘要"}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            }
        return httpx.Response(200, json=body, request=httpx.Request("POST", u))

    def cleanup(u, **opts):
        cleaned.append(u)
        return httpx.Response(200, json={"deleted": True})

    monkeypatch.setattr(q.settings, "llm_provider", "deepseek")
    monkeypatch.setattr(q.settings, "llm_api_key", "qa-test")
    monkeypatch.setattr(q.settings, "llm_base_url", "https://api.deepseek.com")
    monkeypatch.setattr(q.httpx, "post", post)
    monkeypatch.setattr(q.httpx, "delete", cleanup)
    monkeypatch.setattr(q, "log_usage", lambda **k: None)
    result = client.post("/qa/ask", json=req)
    assert result.status_code == 200, result.text
    assert (
        result.json()["conclusion"] == "材料摘要"
        and len(result.json()["attachments"]) == 2
    )
    assert cleaned == ["https://api.deepseek.com/files/file-trial"]
    assert client.delete(path).json()["used"] == 4
    assert client.delete(url + "/" + fid2).json()["used"] == 0
    with local() as db:
        assert not db.scalar(select(q.QaPart))
