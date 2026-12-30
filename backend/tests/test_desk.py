from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.api.auth_deps import get_current_admin, get_current_user
from app.api.v1 import forum, reader
from app.core.db import Base, get_db
from app.daily import ArticleText, CHANNELS, listings, publish
from app.models.desk import Issue, Post, Source
from app.models.user import User


@pytest.fixture()
def setup(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'desk.db'}", connect_args={"check_same_thread": False})
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    session = sessionmaker(engine, expire_on_commit=False)
    with session.begin() as db:
        for name in ("alpha", "bravo", "reviewer"):
            db.add(User(id=name, username=name, display_name="private", password_hash="disabled"))
    api = FastAPI()
    api.include_router(reader.router)
    api.include_router(forum.router)

    def database():
        with session() as db:
            yield db

    api.dependency_overrides[get_db] = database
    client = TestClient(api)

    def login(name):
        with session() as db:
            user = db.get(User, name)
        api.dependency_overrides[get_current_user] = lambda: user

    yield client, login, session
    engine.dispose()


def test_reader_rejects_foreign_links_and_hidden_scripts():
    page = '<a title="退税流程说明" href="./202612/t1.htm">新闻</a><span>2026-12-20</span>'
    for target in ("https://example.org/test.htm", "javascript:alert(1)", "//127.0.0.1/a.html"):
        assert not list(listings(page.replace("./202612/t1.htm", target), CHANNELS[0], date(2026,12,21)))
    assert not list(listings(page, CHANNELS[0], date(2026,12,19)))
    assert len(list(listings(page, CHANNELS[0], date(2026,12,21)))) == 1
    body = ArticleText().extract('<div class="my_doccontent"><script>hidden</script>'+ "正文"*25 +'</div>导航')
    assert body == "正文"*25


def sample(ch, day, known):
    return [dict(title="增值税留抵退税说明", url="https://szs.mof.gov.cn/example.htm",
                 category=ch[1],publisher=ch[0],published=day,excerpt="案例中的资料。"*30)] + [
        dict(title=f"税务新闻{i}",url=f"https://szs.mof.gov.cn/{i}.htm",category=ch[1],
             publisher=ch[0], published=day-timedelta(days=8+i//2),excerpt="公开材料"*16)
        for i in range(190)], True


def test_daily_dedupe_dates_and_archive(setup):
    c, _, session = setup
    d = date(2026,12,25)
    with session() as db:
        publish(db,d,sample,False)
        assert publish(db,d,sample,False) == "当期已发布"
        publish(db,d+timedelta(days=1),sample,False)
        assert db.query(Source).count() == 191
        assert db.query(Issue).count() == 9
        assert len(reader.related(db, "留抵退税怎么办")) == 1
        with pytest.raises(RuntimeError):
            publish(db,d+timedelta(days=2),lambda *args:([],False),False)
    assert c.get("/reader/daily").json()["issue"]["added"] == 0
    assert c.get("/reader/daily?day=2026-12-25").json()["issue"]["added"] == 191
    assert c.get("/reader/archive?q=增值税").json()["items"][0]["title"] == "增值税留抵退税说明"
    dates = c.get("/reader/daily").json()["dates"]
    assert len(dates) == 9
    unique = set()
    for day in dates[1:]:
        items = c.get("/reader/daily?day="+day).json()["issue"]["articles"]
        assert len(items) == len({r["title"] for r in items}) == 22
        assert all(r["published"] <= day for r in items)
        unique.update(r["url"] for r in items)
    assert len(unique) == 176
    assert not c.get("/reader/archive?q=%25").json()["items"]


def test_short_edition_never_published(setup):
    _, _, session = setup
    with session() as db:
        with pytest.raises(RuntimeError, match="候选仅"):
            publish(db,date(2026,12,25),lambda *args:(sample(*args)[0][:19],True),False)
        assert db.query(Issue).count() == 0


def test_forum_access_lifecycle_and_moderation(setup):
    c, login, session = setup
    assert c.get("/forum").status_code == 401
    login("alpha")
    assert c.get("/admin/forum").status_code == 403
    assert c.post("/forum", json={"title":"怎么核实信息","body":"请联系我 13800000000"}).status_code == 400
    payload = {"title":"留抵退税操作问题","body":"补齐资料后下一步怎么走？"}
    pid = c.post("/forum",json=payload).json()["id"]
    assert c.post("/forum",json=payload).status_code == 409
    login("bravo")
    view = c.get("/forum/"+pid)
    assert "private" not in view.text and "alpha" not in view.text
    for action in ["resolve","delete"]:
        assert c.post("/forum/"+pid+"/"+action).status_code == 403
    reply = c.post("/forum",json={"body":"核对提交记录","parent":pid}).json()["id"]
    for kind in ["helpful","bookmark","report"]:
        for _ in range(2):
            assert c.post("/forum/"+pid+"/react",json={"kind":kind,"reason":"待核实"}).status_code == 200
    assert c.get("/forum?scope=saved").json()["items"][0]["helpful"] == 1
    login("alpha")
    assert c.post("/forum/"+pid+"/resolve").is_success
    assert not c.get("/forum?scope=open").json()["items"]
    with session() as db:
        assert not reader.related(db, "留抵退税")
        admin = db.get(User,"reviewer")
    c.app.dependency_overrides[get_current_admin] = lambda:admin
    assert len(c.get("/admin/forum").json()["items"]) == 1
    assert c.post("/admin/forum/"+pid+"/hide").is_success
    assert c.get("/forum/"+pid).status_code == 404
    assert c.post("/forum/"+reply+"/react",json={"kind":"helpful"}).status_code == 404
    assert c.post("/admin/forum/"+pid+"/restore").is_success
    assert c.get("/forum/"+pid).json()["post"]["replies"] == 1
    assert c.post("/forum/"+pid+"/delete").is_success
    with session() as db:
        assert not db.scalar(select(Post))


def test_account_social_feed_and_portraits(setup):
    import base64
    c, login, session = setup
    assert c.get("/community/me").status_code == 401
    login("alpha")
    old = c.post("/forum",json={"title":"早期匿名文章","body":"这是旧版帖"}).json()["id"]
    assert c.get("/community/me").json()["handle"] == "alpha"
    assert c.post("/community/me",json={"name":"新昵称","pixels":"bad"}).status_code == 422
    rgb = base64.b64encode(b"abc" * 160**2).decode()
    saved = c.post("/community/me",json={"name":"小林","bio":"企业财务","pixels":rgb}).json()
    assert saved["avatar"] and saved["bio"] == "企业财务"
    avatar = "/community/avatar/"+saved["avatar"]
    assert c.get(avatar).json()["url"].startswith("data:image/png;base64,iVBOR")
    post = c.post("/forum", json={"kind":"动态","body":"今天分享一条经验","as_account":True}).json()["id"]
    assert c.post("/community/member/alpha/follow",json={"active":True}).status_code==400
    login("bravo")
    assert "alpha" not in c.get("/forum/"+old).text
    card=c.get("/forum/"+post).json()["post"]["profile"]
    assert card["name"]=="小林" and card["avatar"]==saved["avatar"] and not card["mine"]
    assert len(c.get("/community/people?q=@alpha").json()["items"])==1
    for _ in range(2):
        assert c.post("/community/member/alpha/follow",json={"active":True}).json()["followers"]==1
    assert [x["id"] for x in c.get("/forum?scope=following").json()["items"]]==[post]
    for kind in ("helpful","bookmark"):
        assert c.post("/forum/"+post+"/react",json={"kind":kind}).is_success
    assert c.get("/community/member/alpha").json()["likes"]==1
    assert c.get("/community/people?scope=followers&handle=alpha").json()["items"][0]["mine"]
    assert c.get("/forum?scope=saved").json()["items"][0]["id"]==post
    assert c.post("/community/member/alpha/follow",json={"active":False}).json()["followers"]==0
    assert not c.get("/forum?scope=following").json()["items"]
    login("alpha")
    assert not c.get("/forum?scope=saved").json()["items"]
    assert c.post("/community/me",json={"name":"会计小林","pixels":""}).json()["avatar"]==""
    assert c.get(avatar).status_code==404
    assert c.get("/forum?member=alpha").json()["items"][0]["author"]=="会计小林"
    assert len(c.get("/forum?member=alpha").json()["items"])==1
    with session.begin() as db:
        user=db.get(User,"reviewer")
        user.phone="13900000000"
        user.username="u13900000000"
        user.display_name=user.phone
    login("reviewer")
    assert "13900000000" not in c.get("/community/me").text
