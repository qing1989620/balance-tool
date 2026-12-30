"""管理后台回归测试。

锁定：
1. 普通用户 token 访问 /admin/* 必须 403；
2. 管理员账号可登录并读取总览/用户列表/详情；
3. 停用会撤销会话；
4. 删除用户会清掉档案、问答与快照，且管理员不能删除自己。
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.api.v1 import admin as admin_api, ops, studio, projects
from app.core.db import Base, get_db
from app.core.security import hash_password, new_token, session_expiry
from app.models.qa import QaMessage, QaSession
from app.models.user import CalcSnapshot, User, UserProfile, UserSession


@pytest.fixture()
def ctx(tmp_path: Path) -> tuple[TestClient, sessionmaker]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'admin.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = local()
        try:
            yield db
        finally:
            db.close()

    probe = FastAPI()
    probe.include_router(admin_api.router, prefix="/api/v1")
    probe.include_router(studio.router, prefix="/api/v1")
    probe.include_router(projects.router, prefix="/api/v1")
    probe.include_router(projects.public, prefix="/api/v1")
    probe.include_router(ops.router, prefix="/api/v1")
    probe.dependency_overrides[get_db] = override_db
    return TestClient(probe), local


def _make_user(local: sessionmaker, username: str, password: str, *, is_admin: bool = False) -> tuple[str, str]:
    with local() as db:
        user = User(
            username=username,
            password_hash=hash_password(password),
            display_name=username,
            is_admin=is_admin,
        )
        db.add(user)
        db.flush()
        token = new_token()
        db.add(UserSession(token=token, user_id=user.id, expires_at=session_expiry()))
        db.commit()
        return user.id, token


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/v1/admin/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_normal_user_cannot_access_admin(ctx: tuple[TestClient, sessionmaker]) -> None:
    client, local = ctx
    _, token = _make_user(local, "normal", "abc12345")
    response = client.get("/api/v1/admin/overview", headers=_auth(token))
    assert response.status_code == 403


def test_admin_login_and_overview(ctx: tuple[TestClient, sessionmaker]) -> None:
    client, local = ctx
    _make_user(local, "admin", "adminpass123", is_admin=True)
    _make_user(local, "alice", "abc12345")
    token = _login(client, "admin", "adminpass123")

    overview = client.get("/api/v1/admin/overview", headers=_auth(token))
    assert overview.status_code == 200, overview.text
    assert overview.json()["users"]["total"] == 1
    assert overview.json()["users"]["active"] == 1

    users = client.get("/api/v1/admin/users", headers=_auth(token))
    assert users.status_code == 200
    assert users.json()["total"] == 1
    assert users.json()["items"][0]["username"] == "alice"
    assert users.json()["items"][0]["email"] is None


def test_admin_detail_toggle_and_delete(ctx: tuple[TestClient, sessionmaker]) -> None:
    client, local = ctx
    _make_user(local, "admin", "adminpass123", is_admin=True)
    user_id, _ = _make_user(local, "bob", "abc12345")
    with local() as db:
        db.add(UserProfile(user_id=user_id, annual_income=240000, children_count=1))
        session = QaSession(user_id=user_id, title="测试会话")
        db.add(session)
        db.flush()
        db.add(QaMessage(session_id=session.id, role="user", text="你好"))
        db.add(CalcSnapshot(user_id=user_id, period="2026-12", grade="B", final_score=82))
        db.commit()

    token = _login(client, "admin", "adminpass123")
    detail = client.get(f"/api/v1/admin/users/{user_id}", headers=_auth(token))
    assert detail.status_code == 200, detail.text
    assert detail.json()["profile"]["annual_income"] == 240000
    assert detail.json()["counts"]["qa_sessions"] == 1

    off = client.post(f"/api/v1/admin/users/{user_id}/active", json={"active": False}, headers=_auth(token))
    assert off.status_code == 200
    assert off.json()["is_active"] is False
    with local() as db:
        sessions = db.execute(select(UserSession).where(UserSession.user_id == user_id)).scalars().all()
        assert sessions == []

    deleted = client.delete(f"/api/v1/admin/users/{user_id}", headers=_auth(token))
    assert deleted.status_code == 200, deleted.text
    with local() as db:
        assert db.get(User, user_id) is None
        assert db.execute(select(QaSession).where(QaSession.user_id == user_id)).scalars().all() == []
        assert db.execute(select(QaMessage).where(QaMessage.text == "你好")).scalars().all() == []


def test_admin_can_adjust_user_points(ctx: tuple[TestClient, sessionmaker]) -> None:
    client, local = ctx
    _make_user(local, "admin", "adminpass123", is_admin=True)
    user_id, _ = _make_user(local, "points_user", "abc12345")
    token = _login(client, "admin", "adminpass123")

    detail = client.get(f"/api/v1/admin/users/{user_id}", headers=_auth(token))
    assert detail.status_code == 200, detail.text
    assert detail.json()["points"]["balance"] == 0

    add = client.post(
        f"/api/v1/admin/users/{user_id}/points",
        json={"delta": 200, "reason": "活动奖励"},
        headers=_auth(token),
    )
    assert add.status_code == 200, add.text
    assert add.json()["balance"] == 200

    deduct = client.post(
        f"/api/v1/admin/users/{user_id}/points",
        json={"delta": -50, "reason": "人工扣减"},
        headers=_auth(token),
    )
    assert deduct.status_code == 200, deduct.text
    assert deduct.json()["balance"] == 150

    over = client.post(
        f"/api/v1/admin/users/{user_id}/points",
        json={"delta": -999, "reason": "超额扣减"},
        headers=_auth(token),
    )
    assert over.status_code == 400
    assert "可扣积分不足" in over.json()["detail"]


def test_admin_cannot_delete_self(ctx: tuple[TestClient, sessionmaker]) -> None:
    client, local = ctx
    admin_id, _ = _make_user(local, "admin", "adminpass123", is_admin=True)
    token = _login(client, "admin", "adminpass123")
    response = client.delete(f"/api/v1/admin/users/{admin_id}", headers=_auth(token))
    assert response.status_code == 404



def test_admin_ops(ctx, monkeypatch):
    client, local = ctx
    identity, regular = _make_user(local, "admin", "adminpass123", is_admin=True)
    uid, other = _make_user(local, "other", "userpass123")
    calls = []
    monkeypatch.setattr(ops, "_bridge", lambda path, actor, **kw: calls.append((path, actor, kw)) or {})
    base = "/api/v1/admin/ops/"
    assert client.get(base + "state").status_code == 401
    for token in (regular, other):
        assert client.get(base + "state", headers=_auth(token)).status_code == 403
    auth = _auth(_login(client, "admin", "adminpass123"))
    result = client.get(base + "state", headers=auth)
    assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
    operator = calls[-1][1]
    assert operator.startswith(identity+"_") and len(operator) == 57
    assert calls.pop() == ("state", operator, {})
    auth2 = _auth(_login(client, "admin", "adminpass123"))
    assert client.get(base+"state", headers=auth2).status_code == 200
    assert calls.pop()[1] != operator
    for level in ("read","platform","host"):
        body = {"level":level}
        assert client.post(base+"scope",headers=auth,json=body).status_code == 200
        assert calls.pop() == ("scope",operator,{"level":level})
    assert client.post(base+"scope",headers=auth,json={"level":"root"}).status_code == 422
    assert client.post(base + "chat", headers=auth, json={"message": "/check", "actor": uid}).status_code == 422
    assert client.post(base + "chat", headers=auth, json={"message": "/check"}).status_code == 200
    assert calls.pop() == ("chat", operator, {"message": "/check"})
    decision = dict(decision="approve", request_id="a"*24)
    def submit(**kwargs):
        return client.post(base + "decide", headers=auth, json={**decision, **kwargs}).status_code
    assert submit(request_id="../") == 422
    assert submit() == 200
    assert calls.pop() == ("decide", operator, decision)
    assert submit(decision="reject") == 200
    assert client.post(f"/api/v1/admin/users/{identity}/revoke", headers=auth).status_code == 404
    assert client.post(f"/api/v1/admin/users/{uid}/revoke", headers=auth).json() == {"count": 1}
    with local() as db:
        assert db.get(UserSession, other) is None
        assert db.get(User, uid).is_active



def test_admin_workspace(ctx, monkeypatch, tmp_path):
    client, local = ctx
    monkeypatch.setattr(studio.studio, "ROOT", tmp_path / "private")
    monkeypatch.setattr(studio, "shutil", SimpleNamespace(disk_usage=lambda _: SimpleNamespace(free=10*1024**3)))
    _make_user(local, "admin", "adminpass123", is_admin=True)
    auth = _auth(_login(client, "admin", "adminpass123"))
    base = "/api/v1/admin/studio/"
    account = dict(username="reader",password="uniquepass123",create=True,active=True,rights=["upload"],level="read")
    assert client.post(base+"accounts", headers=auth, json=account).status_code == 200
    sub = _auth(_login(client, "reader", "uniquepass123"))
    assert client.get(base+"me",headers=sub).json()["owner"] is False
    for path in ("accounts","key","billing"):
        assert client.get(base+path,headers=sub).status_code == 403
    for path in ("users","usage","overview"):
        assert client.get("/api/v1/admin/"+path,headers=sub).status_code == 403
    assert client.post(base+"accounts",headers=sub,json=account).status_code == 403
    assert client.post("/api/v1/admin/ops/scope",headers=sub,json={"level":"host"}).status_code == 403
    t = client.post(base+"threads",headers=auth,json={"budget":1000000}).json()
    path = base+"threads/"+t["id"]
    assert client.get(path,headers=sub).status_code == 404
    file = client.post(path+"/files",headers=auth,files={"file":("../../a.txt", b"hello")}).json()
    assert client.get(base+"files/"+file["id"],headers=sub).status_code == 404
    assert client.get(base+"files/"+file["id"],headers=auth).content == b"hello"
    histories = []
    def answer(actor, question, bridge, context=None):
        histories.append((question,context))
        studio.ops_agent.meter.get().append((100,10,50))
        return {"text":"回复"}
    monkeypatch.setattr(studio.ops_agent,"respond",answer)
    result = client.post(path+"/send",headers=auth,json={"text":"test","files":[file["id"]]}).json()
    assert result["usage"]["incoming"] == 100 and "hello" in histories[0][0]
    detail = client.get(path,headers=auth).json()
    assert detail["title"]=="test" and len(detail["turns"])==1
    client.post(path+"/toggle/"+detail["turns"][0]["id"],headers=auth)
    client.post(path+"/send",headers=auth,json={"text":"next"})
    assert histories[1][1] == []
    assert client.delete(path,headers=auth).status_code == 200
    assert not (studio.studio.ROOT / file["id"]).exists()
    monkeypatch.setattr(studio.studio,"balance",lambda secret: [])
    assert client.post(base+"key",headers=auth,json={"secret":"fake-key-for-testing"}).status_code == 200
    assert "fake-key" not in client.get(base+"key",headers=auth).text
    assert client.get(base+"billing",headers=auth).json()["all"]["incoming"]==200
    account.update(create=False, active=False)
    client.post(base+"accounts",headers=auth,json=account)
    assert client.get(base+"me",headers=sub).status_code == 401



def test_upload_resume_and_integrity(ctx, monkeypatch, tmp_path):
    import hashlib
    client, local = ctx
    monkeypatch.setattr(studio.studio, "ROOT", tmp_path / "store")
    space = SimpleNamespace(free=10*1024**3)
    monkeypatch.setattr(studio, "shutil", SimpleNamespace(disk_usage=lambda _: space))
    _make_user(local, "admin", "adminpass123", is_admin=True)
    auth = _auth(_login(client, "admin", "adminpass123"))
    base = "/api/v1/admin/studio/"
    tid = client.post(base+"threads", headers=auth, json={}).json()["id"]
    path = base+"threads/"+tid
    maximum = 500*1024**2
    m = {"name":"release.zip", "size":maximum+1, "hashes":["a"*64]*63}
    assert client.post(path+"/transfers", headers=auth, json=m).status_code == 413
    m["size"] = maximum
    space.free = studio.RESERVE + maximum - 1
    assert client.post(path+"/transfers", headers=auth, json=m).status_code == 507
    space.free = 10*1024**3
    task = client.post(path+"/transfers", headers=auth, json=m).json()
    assert task["size"] == maximum
    assert client.delete(base+"transfers/"+task["id"], headers=auth).status_code == 200
    monkeypatch.setattr(studio,"CHUNK",8)
    a,b = b"abcdefgh", b"xyz"
    info = dict(name="release.zip", size=len(a+b), hashes=[hashlib.sha256(p).hexdigest() for p in (a,b)])
    fid = client.post(path+"/transfers", headers=auth, json=info).json()["id"]
    def part(offset, data):
        return client.post(path+"/files",headers=auth,files={"file":("blob",data)},
                           data={"transfer":fid,"offset":str(offset)})
    assert part(8,b).status_code == 409
    assert part(0,a).json()["received"] == 8
    assert part(0,a).json()["received"] == 8
    assert client.get(base+"files/"+fid, headers=auth).status_code == 404
    assert part(8,b"bad").status_code == 422
    assert client.post(path+"/transfers",headers=auth,json={**info,"resume":fid}).json()["received"] == 8
    assert part(8,b).json()["sha256"] == hashlib.sha256(a+b).hexdigest()
    assert part(8,b).status_code == 200
    assert client.get(base+"files/"+fid,headers=auth).content == a+b
    detail=client.get(path,headers=auth).json()
    assert not detail["uploads"] and detail["usage"] == len(a+b)
    assert not detail["files"][0]["readable"]
    monkeypatch.setattr(studio, "QUOTA", 15)
    assert client.post(path+"/transfers",headers=auth,json={**info,"name":"second"}).status_code == 413
    assert client.delete(base+"files/"+fid,headers=auth).status_code==200
    assert client.get(path,headers=auth).json()["usage"]==0



def test_personal_office(ctx, monkeypatch, tmp_path):
    client, local = ctx
    root = tmp_path / "studio"
    monkeypatch.setattr(studio.studio, "ROOT", root)
    monkeypatch.setattr(studio, "shutil", SimpleNamespace(disk_usage=lambda _: SimpleNamespace(free=30*1024**3)))
    monkeypatch.setattr(studio.ops_agent, "configured", lambda: True)
    monkeypatch.setattr(studio, "_bridge", lambda *_: pytest.fail("private AI reached ops gateway"))
    def answer(messages, tools):
        assert tools == []
        assert "my homework" in messages[-1]["content"]
        return {"content": "a plan"}
    monkeypatch.setattr(studio.ops_agent, "_ask", answer)
    owner, _ = _make_user(local, "admin", "adminpass123", is_admin=True)
    auth = _auth(_login(client, "admin", "adminpass123"))
    base = "/api/v1/admin/studio/"
    def post(route, data, headers=auth):
        return client.post(base+route, json=data, headers=headers)
    def read(route, headers=auth):
        return client.get(base+route, headers=headers)
    def upload(tid, contents, headers=auth):
        return client.post(base+"threads/"+tid+"/files", headers=headers, files={"file":("test.txt",contents)})
    folder = post("personal",{}).json()
    assert folder["quota"] == 8*1024**3 and folder["personalQuota"] == 3*1024**3
    fid = folder["id"]
    assert post("personal",{}).json()["id"] == fid
    assert client.delete(base+"threads/"+fid, headers=auth).status_code == 400
    work = post("threads",{}).json()["id"]
    private = post("threads",{"personal":True}).json()["id"]
    assert [t["id"] for t in read("threads").json()] == [work]
    assert [t["id"] for t in read("threads?personal=true").json()] == [private]
    item = upload(fid, b"my homework").json()["id"]
    assert (root/"personal"/owner/item).is_file()
    public_item = upload(work,b"work").json()["id"]
    assert upload(private,b"bad").status_code == 400
    for tid, other in [(work,item),(private, public_item)]:
        assert post("threads/"+tid+"/send",{"text":"hello","files":[other]}).status_code == 400
    result = post("threads/"+private+"/send",{"text":"help me","files":[item]})
    assert result.json()["text"] == "a plan"
    assert client.delete(base+"threads/"+private, headers=auth).status_code == 200
    assert read("files/"+item).content == b"my homework"
    stats = post("personal",{}).json()
    assert stats["usage"] == 15 and stats["personalUsage"] == 11
    monkeypatch.setattr(studio, "PRIVATE_QUOTA", 12)
    assert upload(fid,b"overflow").status_code == 413
    assert upload(work,b"more").status_code == 200
    monkeypatch.setattr(studio, "QUOTA", 19)
    assert upload(fid,b"x").status_code == 413
    account = dict(username="student",password="student123456",create=True,active=True,rights=[],level="read")
    assert post("accounts",account).status_code == 200
    def login():
        return _auth(_login(client,"student","student123456"))
    sub = login()
    assert post("personal",{},sub).status_code == 403
    assert post("threads",{"personal":True},sub).status_code == 403
    account.update(create=False, rights=["personal"])
    assert post("accounts",account).status_code == 200
    sub = login()
    own = post("personal",{},sub).json()
    assert own["id"] != fid and own["quota"]==2*1024**3
    assert read("files/"+item,sub).status_code == 404
    assert read("threads/"+fid,sub).status_code == 404
    subfile = upload(own["id"],b"private",sub).json()["id"]
    assert read("files/"+subfile).status_code == 404
    work2 = post("threads",{},sub).json()["id"]
    assert upload(work2,b"bad",sub).status_code == 403
    account.update(rights=["upload"])
    post("accounts",account)
    assert read("files/"+subfile,sub).status_code == 401
    sub = login()
    assert read("files/"+subfile,sub).status_code == 403
    assert read("threads/"+own["id"],sub).status_code == 403


@pytest.fixture
def project_client(ctx, tmp_path, monkeypatch):
    client, local = ctx
    monkeypatch.setattr(studio.studio, "ROOT", tmp_path / "studio")
    monkeypatch.setattr(studio, "RESERVE", 0)
    _make_user(local, "admin", "adminpass123", is_admin=True)
    client.headers.update(_auth(_login(client, "admin", "adminpass123")))
    return client


BASE = "/api/v1/admin/studio/"
PROJECT = BASE + "projects"


def batch(c, *changes, private=False, root=""):
    return c.post(PROJECT, json={"personal": private, "changes": list(changes), "root": root})


def test_scoped_editor(project_client, monkeypatch):
    c = project_client
    folder = dict(action="mkdir", path="demo")
    file = dict(action="save", path="demo/文稿.txt", text="test")
    assert batch(c, folder, file, private=True).is_success
    assert not c.get(PROJECT).json()["nodes"]
    data = c.get(PROJECT + "?personal=true").json()
    assert data["personalUsage"] == data["usage"] == 4
    editor = PROJECT + "/file"
    params = dict(path=file["path"], personal=True)
    rev = c.get(editor, params=params).json()["revision"]
    assert batch(c, file, private=True).status_code == 409
    assert batch(c, dict(file, revision=rev, text="new"), private=True, root="demo").is_success
    assert batch(c, dict(file, revision=rev), private=True).status_code == 409
    assert batch(c, dict(file, path="elsewhere"), private=True, root="demo").status_code == 409
    for path in ("../abc", "a/../test", "/root", "a\\b", "name//other"):
        assert batch(c, dict(file, path=path)).status_code == 422
    monkeypatch.setattr(studio, "PRIVATE_QUOTA", 5)
    assert batch(c, dict(file, path="x"), private=True).status_code == 413
    assert batch(c, folder, dict(file, path="demo/../abc")).status_code == 422
    assert c.get(PROJECT).json()["nodes"] == []
    move = dict(action="move", path="demo", target="new", revision=next(
        n["revision"] for n in data["nodes"] if n["directory"]))
    assert batch(c, move, private=True).is_success
    info = c.get(editor, params=dict(params, path="new/文稿.txt")).json()
    assert info["text"] == "new"
    assert batch(c, dict(action="remove", path=info["path"], revision=info["revision"]), private=True).is_success


def test_site_snapshot(project_client):
    c = project_client
    file = dict(action="save", path="demo/index.html", text="hello")
    assert batch(c, dict(action="mkdir", path="demo"), file).is_success
    rev = c.get(PROJECT+"/file?path=demo/index.html").json()["revision"]
    data = dict(folder="demo", personal=False, slug="abc", files={"index.html": rev})
    endpoint = PROJECT + "/publish"
    assert c.post(endpoint, json=data).is_success
    assert c.post(endpoint, json=data).status_code == 409
    assert batch(c, dict(file, revision=rev, text="revised")).is_success
    public = "/api/v1/sites/abc/"
    r = c.get(public, headers={"Authorization": ""})
    assert r.text == "hello" and "sandbox allow-scripts;" in r.headers["Content-Security-Policy"]
    assert c.get(public+".env").status_code == 404
    state = c.get(PROJECT).json()
    data.update(previous=state["sites"][0]["touched"])
    assert state["usage"] == 12
    assert c.post(endpoint, json=data).status_code == 409
    data["files"]["index.html"] = c.get(PROJECT+"/file?path=demo/index.html").json()["revision"]
    assert c.post(endpoint, json=data).is_success
    assert c.get(public).text == "revised"
    data.update(previous=c.get(PROJECT).json()["sites"][0]["touched"], remove=True)
    assert c.post(endpoint, json=data).is_success
    assert c.get(public).status_code == 404
    assert c.get(PROJECT).json()["usage"] == 7


def test_project_permissions(project_client, monkeypatch, tmp_path):
    c = project_client
    monkeypatch.setattr(projects, "MOUNTS", {"demo": tmp_path})
    (tmp_path/"test.txt").write_text("sample")
    (tmp_path/".env").write_text("not readable")
    assert c.get(PROJECT+"/reference?path=demo/test.txt").json()["text"] == "sample"
    assert c.get(PROJECT+"/reference?path=demo/.env").status_code == 403
    assert c.get(PROJECT+"/reference?path=demo/../other.txt").status_code == 422
    assert batch(c, dict(action="save", path="note.txt", text="private")).is_success
    assert c.post(BASE+"accounts", json=dict(username="limited", password="limited-pass-99", create=True,
                                            active=True, rights=["upload"], level="read")).is_success
    c.headers.update(_auth(_login(c, "limited", "limited-pass-99")))
    assert c.get(PROJECT).json()["nodes"] == []
    assert c.get(PROJECT+"/file?path=note.txt").status_code == 404
    assert c.get(PROJECT+"?personal=true").status_code == 403
    assert c.get(PROJECT+"/reference").status_code == 403
    assert c.post(PROJECT+"/publish", json=dict(personal=False, folder="test", slug="abc", files={})).status_code == 403


def test_file_tools_and_model_selection(project_client, monkeypatch):
    c = project_client
    assert batch(c, dict(action="mkdir", path="demo"), dict(action="save", path="demo/a.txt", text="A"),
                 dict(action="save", path="another.txt", text="B"), private=True).is_success
    tid = c.post(BASE+"threads", json={"personal": True}).json()["id"]
    endpoint = BASE+"threads/"+tid+"/send"
    assert c.post(endpoint, json=dict(text="test", model="bad")).status_code == 400
    monkeypatch.setattr(studio.ops_agent, "configured", lambda: True)
    calls = iter([("list_files", '{"path":""}'), ("read_file", '{"path":"a.txt"}'),
                  ("propose_file", '{"path":"a.txt","text":"new"}')])

    def ask(messages, tools):
        assert studio.ops_agent.model() == "deepseek-v4-pro"
        assert not any("another.txt" in str(m) for m in messages)
        studio.ops_agent.meter.get().append((1000, 0, 100))
        call = next(calls, None)
        if not call:
            return {"content": "ready for review"}
        return {"tool_calls": [{"id": call[0], "function": {"name": call[0], "arguments": call[1]}}]}

    monkeypatch.setattr(studio.ops_agent, "_ask", ask)
    response = c.post(endpoint, json=dict(text="edit", model="deepseek-v4-pro", project="demo"))
    assert response.is_success, response.text
    reply = response.json()
    assert reply["usage"]["low"] == pytest.approx(0.0234)
    assert reply["model"] == "deepseek-v4-pro" and reply["changes"][0]["path"] == "demo/a.txt"
    assert c.get(PROJECT+"/file?personal=true&path=demo/a.txt").json()["text"] == "A"
    assert batch(c, *reply["changes"], private=True, root="demo").is_success
    assert c.get(PROJECT+"/file?personal=true&path=demo/a.txt").json()["text"] == "new"


def test_import_folder_and_attachments(project_client):
    c = project_client
    path = PROJECT + "/local?personal=true&path=web/static/icon.png"
    uploaded = {"file": ("icon.png", b"binary\0data")}
    assert c.post(path, files=uploaded).is_success
    assert c.post(path, files=uploaded).status_code == 409
    assert c.get(PROJECT+"/file?path=web/static/icon.png&personal=true&download=true").content == b"binary\0data"
    tid = c.post(BASE+"personal").json()["id"]
    fid = c.post(BASE+"threads/"+tid+"/files", files=uploaded).json()["id"]
    item = dict(path="other.png", action="import", attachment=fid)
    assert batch(c, item).status_code == 403
    assert batch(c, item, private=True).is_success
    assert c.get(PROJECT+"?personal=true").json()["personalUsage"] == 33


def test_private_pdf_search_and_recovery(project_client, monkeypatch):
    c = project_client
    folder = c.post(BASE+"personal").json()["id"]
    item = c.post(BASE+f"threads/{folder}/files", files={"file": ("notes.pdf", b"%PDF-1.4\n\x00\xff")}).json()
    assert item["pdf"] and item["readable"]
    doc = "【第 1 页】\nSampleDoc321"
    monkeypatch.setattr(studio.studio_reader, "extract", lambda *_: doc)
    assert c.get(BASE+"files/"+item["id"]+"/preview").json()["text"] == doc
    tid = c.post(BASE+"threads", json={"personal": True}).json()["id"]
    endpoint = BASE+"threads/"+tid+"/send"
    monkeypatch.setattr(studio.ops_agent, "configured", lambda: True)
    monkeypatch.setattr(studio, "_bridge", lambda *_: pytest.fail("unexpected bridge"))
    wire = "<｜｜DSML｜｜ calls><｜｜DSML｜｜ invoke name=\"list_files\">"
    assert studio.ops_agent.safe_answer({"text":wire})["retry"]
    assert studio.ops_agent.safe_answer({"text":"DSML 是什么"})["text"] == "DSML 是什么"
    monkeypatch.setattr(studio.ops_agent, "_ask", lambda *a: {"content": wire})
    failed = c.post(endpoint, json={"text": "old question"}).json()
    assert failed["retry"] and "DSML" not in failed["text"]
    seen = []

    def search(query):
        seen.append(query)
        return [dict(url="https://example.org", title="public", snippet="public page")], True

    def ask(messages, tools):
        assert tools == []
        assert all("old question" not in m["content"] and "DSML" not in m["content"] for m in messages)
        assert "SampleDoc321" in messages[-1]["content"] and "public page" in messages[-1]["content"]
        return {"content": "lesson"}

    monkeypatch.setattr(studio.ops_agent, "_ask", ask)
    monkeypatch.setattr(studio.studio_reader, "lookup", search)
    r = c.post(endpoint, json={"text": "讲解", "files": [item["id"]], "project": "", "search": "public query"})
    assert r.is_success, r.text
    answer = r.json()
    assert answer["text"] == "lesson" and answer["sources"][0]["title"] == "public"
    assert answer["usage"]["low"] == 0.005 and seen == ["public query"]


def test_current_folder_alias_and_pdf_errors(project_client, monkeypatch, tmp_path):
    obj = projects.ProjectTools.__new__(projects.ProjectTools)
    obj.nodes = {"a": {"directory": False}, "sub": {"directory": True}}
    for alias in (".", "./", "/", ""):
        assert obj.call("list_files", projects.Arguments(path=alias)) == ["a", "sub/"]
    with pytest.raises(projects.HTTPException):
        obj.call("list_files", projects.Arguments(path="../"))
    src = tmp_path/"example"
    src.write_bytes(b"%PDF-1.7")
    reader = studio.studio_reader
    monkeypatch.setattr(reader.shutil, "which", lambda x:"pdftotext")
    monkeypatch.setattr(reader.subprocess, "run", lambda *args, **kw: SimpleNamespace(returncode=0))
    with pytest.raises(projects.HTTPException) as exc:
        reader.extract(src, "example.pdf")
    assert exc.value.status_code == 422
    src.write_bytes(b"not a pdf")
    with pytest.raises(projects.HTTPException) as exc:
        reader.extract(src, "example.pdf")
    assert exc.value.status_code == 415


def test_folder_chat_binding(project_client, monkeypatch):
    c = project_client
    assert batch(c, dict(action="mkdir",path="期末"),dict(action="mkdir",path="比赛"),private=True).is_success
    assert c.post(BASE+"threads",json={"workspace":"期末"}).status_code == 404
    response = c.post(BASE+"threads",json={"personal":True,"workspace":"期末"})
    tid=response.json()["id"]
    url=BASE+"threads/"+tid
    assert c.get(BASE+"threads?personal=true").json()[0]["workspace"]=="期末"
    assert c.post(url+"/send",json={"text":"read","project":"比赛"}).status_code == 409
    folder=next(n for n in c.get(PROJECT+"?personal=true").json()["nodes"] if n["path"]=="期末")
    assert batch(c,dict(action="move",path="期末",target="复习",revision=folder["revision"]),private=True).is_success
    assert c.get(url).json()["workspace"]=="复习"
    assert c.patch(url,json={"workspace":"比赛"}).json()["workspace"]=="比赛"
    item=next(n for n in c.get(PROJECT+"?personal=true").json()["nodes"] if n["path"]=="比赛")
    assert batch(c,dict(action="remove",path="比赛",revision=item["revision"]),private=True).is_success
    assert c.get(url).json()["workspace"]==""
    assert c.delete(url).is_success


def test_project_upload_resume_and_scope(project_client,monkeypatch):
    import hashlib
    c=project_client
    monkeypatch.setattr(studio,"CHUNK",8)
    parts=[b"abcdefgh", b"i"]
    manifest=dict(name="a.bin",size=9,hashes=[hashlib.sha256(p).hexdigest() for p in parts])
    params=dict(personal=True,path="test/sub/a.bin")
    def begin():
        return c.post(PROJECT+"/transfers",params=params,json=manifest)
    def tree():
        return c.get(PROJECT+"?personal=true").json()
    def put(part,offset,private=True):
        return c.post(PROJECT+"/local",params={**params,"personal":private},files={"file":("blob",part)},
                      data={"offset":offset,"transfer":fid})
    fid=begin().json()["id"]
    assert tree()["personalUsage"]==9 and not tree()["nodes"]
    assert put(parts[0],0,False).status_code==404
    assert put(b"0"*8,0).status_code==422
    assert put(parts[1],8).status_code==409
    assert put(parts[0],0).json()["received"]==8
    assert put(parts[0],0).json()["received"]==8
    assert begin().json()["received"]==8
    for _ in range(2):
        assert put(parts[1],8).json()["sha256"]==hashlib.sha256(b"abcdefghi").hexdigest()
    assert tree()["personalUsage"]==tree()["usage"]==9 and not tree()["pending"]
    assert c.get(PROJECT+"/file",params={**params,"download":True}).content==b"abcdefghi"
    assert begin().status_code==409
    params["path"]="test/sub/b.bin"
    fid=begin().json()["id"]
    assert put(parts[0],0).is_success
    assert c.delete(PROJECT+"/transfers/"+fid+"?personal=true").is_success
    assert tree()["usage"]==9
    manifest["size"]=500*1024**2+1
    assert begin().status_code==413


def test_automatic_web_search(project_client,monkeypatch):
    monkeypatch.setattr(studio.ops_agent, "configured", lambda: True)
    c=project_client
    tid=c.post(BASE+"threads",json={"personal":True}).json()["id"]
    url=BASE+"threads/"+tid+"/send"
    seen=[]
    def ask(messages,tools):
        if "检索规划器" in messages[0]["content"]:
            assert "private@example.com" not in messages[-1]["content"]
            return {"content":"高校 教材"}
        return {"content":"已核实 [1]"}
    def search(query):
        seen.append(query)
        return [dict(url="https://example.org",title="教材",snippet="text")],True
    monkeypatch.setattr(studio.ops_agent,"_ask",ask)
    monkeypatch.setattr(studio.studio_reader,"lookup",search)
    r=c.post(url,json={"web":"auto","text":"帮我上网查教材 private@example.com"})
    assert r.is_success, r.text
    assert r.json()["sources"][0]["title"]=="教材"
    assert c.post(url,json={"web":"off","text":"搜索"}).is_success
    assert c.post(url,json={"web":"auto","text":"不要联网"}).is_success
    assert seen==["高校 教材"]


def test_visual_refs_and_scoped_file_tools(project_client, monkeypatch):
    from app.api.v1 import studio_media
    import io
    import zipfile
    c = project_client
    monkeypatch.setattr(studio.ops_agent,"configured",lambda:True)
    monkeypatch.setattr(studio.studio, "key", lambda:"test-only")
    folder = c.post(BASE+"personal").json()["id"]
    files = BASE+"threads/"+folder+"/files"
    tid=c.post(BASE+"threads",json={"personal":True}).json()["id"]
    endpoint=BASE+"threads/"+tid+"/send"
    sample=io.BytesIO()
    with zipfile.ZipFile(sample,"w") as z:
        z.writestr("ppt/slides/slide1.xml", "<slide><p><t>Slide code 155</t></p></slide>")
    image = c.post(files,files={"file":("example.jpg",b"fake-jpeg\0")}).json()
    ppt = c.post(files,files={"file":("slides.pptx",sample.getvalue())}).json()
    assert image["readable"] and ppt["readable"]
    assert "Slide code 155" in c.get(BASE+"files/"+ppt["id"]+"/preview").json()["text"]
    calls=[]
    class Response:
        def __init__(self,data):
            self.data=data
        def raise_for_status(self):
            pass
        def json(self):
            return self.data
        status_code=200
        is_success=True

    def request(url,**kwargs):
        if url.endswith("/files"):
            assert kwargs["data"]["purpose"]=="rich_layout_recognition"
            return Response({"id":"file-test-only"})
        calls.append(kwargs["json"])
        return Response({"choices":[{"message":{"content":"read"}}]})

    removed=[]
    def cleanup(url,**kwargs):
        removed.append(url)
        return Response({"deleted":True})
    monkeypatch.setattr(studio_media.httpx,"post",request)
    monkeypatch.setattr(studio_media.httpx,"delete",cleanup)
    r=c.post(endpoint,json={"files":[image["id"],ppt["id"]],"model":"deepseek-v4-pro","text":"请读文件"})
    assert r.is_success, r.text
    assert calls[0]["model"]=="deepseek-flash" and r.json()["model"]=="deepseek-flash"
    blocks=calls[0]["messages"][-1]["content"]
    assert blocks[1]["type"]=="image_url" and blocks[3]["file_id"]=="file-test-only"
    assert len(removed)==1 and studio_media.active.get() is None
    view=c.get(BASE+"threads/"+tid).text
    assert "file-test-only" not in view and "base64" not in view
    assert c.post(endpoint,json={"text":"你好"}).is_success
    assert isinstance(calls[-1]["messages"][-1]["content"],str)
    assert c.post(PROJECT+"/local?personal=true&path=demo/img.jpeg",files={"file":("img.jpeg",b"test")}).is_success
    assert c.post(PROJECT+"/local?personal=true&path=other.png",files={"file":("other.png",b"other")}).is_success
    lesson=c.post(BASE+"threads",json={"personal":True,"workspace":"demo"}).json()["id"]
    def mock_ask(messages,tools):
        if not any(m["role"]=="tool" for m in messages):
            return {"tool_calls":[{"id":str(i),"function":{"name":"read_file","arguments":'{"path":"'+p+'"}'}}
                                  for i,p in enumerate(["other.png","img.jpeg"])]}
        assert list(studio_media.active.get().sources.values())==["img.jpeg"]
        return {"content":"done"}
    monkeypatch.setattr(studio.ops_agent,"_ask",mock_ask)
    assert c.post(BASE+"threads/"+lesson+"/send",json={"text":"读图","project":"demo"}).json()["text"]=="done"
