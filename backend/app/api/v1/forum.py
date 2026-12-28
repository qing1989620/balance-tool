"""实名账号登录后以固定化名发言。回复、举报、收藏皆不参与政策问答。"""
import hashlib
import re
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.api.auth_deps import CurrentAdmin, CurrentUser
from app.api.v1.reader import DB, brief, iso
from app.models.desk import Post, Reaction, Source, now

router = APIRouter(tags=["forum"])
Kind = Literal["求助", "经验", "热点"]


class Draft(BaseModel):
    title: str = Field("", max_length=90)
    body: str = Field(min_length=2, max_length=3000)
    kind: Kind = "求助"
    source: str | None = Field(None, max_length=32)
    parent: str | None = Field(None, max_length=32)


class Feedback(BaseModel):
    kind: Literal["helpful", "bookmark", "report"]
    active: bool = True
    reason: str = Field("", max_length=100)


def alias(author):
    return "读者 " + hashlib.sha256(("forum:" + author).encode()).hexdigest()[:6].upper()


def lookup(db, pid):
    post = db.get(Post, pid)
    if not post or post.status != "visible":
        raise HTTPException(404, "这条内容已移除或暂不可见")
    if post.parent:
        parent = db.get(Post, post.parent)
        if not parent or parent.status != "visible":
            raise HTTPException(404, "原帖已移除")
    return post


def describe(db, rows, uid):
    ids = [p.id for p in rows]
    if not ids:
        return []
    replies = dict(db.execute(select(Post.parent, func.count()).where(
        Post.parent.in_(ids), Post.status == "visible").group_by(Post.parent)).all())
    votes = dict(db.execute(select(Reaction.post, func.count()).where(
        Reaction.post.in_(ids), Reaction.kind == "helpful").group_by(Reaction.post)).all())
    mine = set(db.execute(select(Reaction.post, Reaction.kind).where(
        Reaction.post.in_(ids), Reaction.actor == uid)).all())
    sources = {r.id: brief(r) for r in db.scalars(select(Source).where(
        Source.id.in_([p.source for p in rows if p.source])))}
    return [dict(id=p.id, kind=p.kind, author=alias(p.author), mine=p.author == uid, title=p.title,
                 body=p.body, source=sources.get(p.source), created=iso(p.created), resolved=p.resolved,
                 replies=replies.get(p.id, 0), helpful=votes.get(p.id, 0),
                 reactions=[k for k in ("helpful", "bookmark", "report") if (p.id, k) in mine])
            for p in rows]


@router.get("/forum")
def feed(user: CurrentUser, db: DB, q: str = Query("", max_length=80), offset: int = Query(0, ge=0),
         kind: Kind | None = None, scope: Literal["all", "mine", "saved", "open"] = "all"):
    stmt = select(Post).where(Post.parent.is_(None), Post.status == "visible")
    if kind:
        stmt = stmt.where(Post.kind == kind)
    if scope == "mine":
        stmt = stmt.where(Post.author == user.id)
    if scope == "saved":
        stmt = stmt.where(exists().where(Reaction.post == Post.id, Reaction.actor == user.id, Reaction.kind == "bookmark"))
    if scope == "open":
        stmt = stmt.where(Post.kind == "求助", Post.resolved.is_(False))
    if q.strip():
        stmt = stmt.where(or_(Post.title.contains(q.strip(), autoescape=True), Post.body.contains(q.strip(), autoescape=True)))
    rows = db.scalars(stmt.order_by(Post.created.desc(), Post.id).offset(offset).limit(16)).all()
    return dict(items=describe(db, rows[:15], user.id), more=len(rows)>15, author=alias(user.id))


@router.get("/forum/{pid}")
def detail(pid: str, user: CurrentUser, db: DB, offset: int = Query(0, ge=0)):
    root = lookup(db, pid)
    if root.parent:
        raise HTTPException(400, "请打开主题帖")
    rows = db.scalars(select(Post).where(Post.parent == pid, Post.status == "visible")
                      .order_by(Post.created, Post.id).offset(offset).limit(31)).all()
    items = describe(db, [root, *rows[:30]], user.id)
    return dict(post=items[0], replies=items[1:], more=len(rows)>30)


@router.post("/forum")
def publish(payload: Draft, user: CurrentUser, db: DB):
    body, title = payload.body.strip(), payload.title.strip()
    if len(body)<2 or (not payload.parent and len(title)<4):
        raise HTTPException(400, "标题至少 4 个字，正文至少 2 个字")
    text = title + " " + body
    if re.search(r"1[3-9]\d{9}|\d{15,}|[\w.+-]+@[\w.-]+\.\w+|(?:https?://|www\.)|[0-9A-Z]{18}", text, re.I):
        raise HTTPException(400, "请去掉联系方式、证件号码或网址。分享官方资料请从日报引用。")
    parent = lookup(db, payload.parent) if payload.parent else None
    if parent and parent.parent:
        raise HTTPException(400, "只能回复主题帖")
    if payload.source is not None and (parent or db.get(Source, payload.source) is None):
        raise HTTPException(400, "引用资料无效")
    recent = db.scalars(select(Post).where(Post.author == user.id, Post.created >= now()-timedelta(minutes=5))).all()
    if len(recent) >= 12:
        raise HTTPException(429, "发布过于频繁，请稍后再试")
    if any(row.body == body and row.parent == payload.parent and row.status == "visible" for row in recent):
        raise HTTPException(409, "你刚刚已经发布过相同内容")
    post = Post(author=user.id, title="" if parent else title, kind=parent.kind if parent else payload.kind,
                body=body, parent=parent.id if parent else None, source=payload.source)
    db.add(post)
    db.commit()
    return {"id": post.id}


@router.post("/forum/{pid}/react")
def react(pid: str, payload: Feedback, user: CurrentUser, db: DB):
    post = lookup(db, pid)
    if post.author == user.id and payload.kind != "bookmark":
        raise HTTPException(400, "不能对自己的内容执行该操作")
    if payload.kind == "report" and (not payload.active or not payload.reason.strip()):
        raise HTTPException(400, "请填写举报原因")
    if payload.kind == "bookmark" and post.parent:
        raise HTTPException(400, "请收藏主题帖")
    row = db.scalar(select(Reaction).filter_by(post=pid, actor=user.id, kind=payload.kind))
    if row and not payload.active:
        db.delete(row)
    if not row and payload.active:
        db.add(Reaction(post=pid, actor=user.id, kind=payload.kind,
                        reason=payload.reason.strip() if payload.kind=="report" else ""))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if not db.scalar(select(Reaction).filter_by(post=pid, actor=user.id, kind=payload.kind)):
            raise
    return {"ok": True}


@router.post("/forum/{pid}/{action}")
def manage(pid: str, action: Literal["delete", "resolve", "reopen"], user: CurrentUser, db: DB):
    post = lookup(db, pid)
    if post.author != user.id:
        raise HTTPException(403, "仅作者可以操作")
    if action == "delete":
        db.delete(post)
    elif post.kind == "求助" and not post.parent:
        post.resolved = action == "resolve"
    else:
        raise HTTPException(400, "仅求助帖可以标记解决")
    db.commit()
    return {"ok": True}


@router.get("/admin/forum")
def queue(admin: CurrentAdmin, db: DB, hidden: bool = False):
    stmt = select(Post)
    if hidden:
        stmt = stmt.where(Post.status == "hidden")
    else:
        stmt = stmt.where(Post.status == "visible", exists().where(
            Reaction.post == Post.id, Reaction.kind == "report", Reaction.reviewed.is_(False)))
    rows = db.scalars(stmt.order_by(Post.created.desc()).limit(80)).all()
    items = describe(db, rows, admin.id)
    for item, row in zip(items, rows):
        item["reasons"] = list(db.scalars(select(Reaction.reason).filter_by(post=row.id, kind="report").limit(12)))
        if row.parent:
            item["title"] = "回复 · " + db.get(Post, row.parent).title
    return {"items": items}


@router.post("/admin/forum/{pid}/{action}")
def moderate(pid: str, action: Literal["hide", "retain", "restore"], admin: CurrentAdmin, db: DB):
    post = db.get(Post, pid)
    if not post:
        raise HTTPException(404, "内容已被删除")
    post.status = "hidden" if action == "hide" else "visible"
    db.execute(update(Reaction).where(Reaction.post == pid, Reaction.kind == "report").values(reviewed=True))
    db.commit()
    return {"ok": True}
