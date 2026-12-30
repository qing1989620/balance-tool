"""社区资料关联登录账号，旧版化名发言不公开身份。回复、举报、收藏皆不参与政策问答。"""
import base64
import struct
import zlib
import hashlib
import re
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.api.auth_deps import CurrentAdmin, CurrentUser
from app.api.v1.reader import DB, brief, iso
from app.models.desk import Post, Reaction, Source, now, Member, Portrait, Follow, Signature, uid
from app.models.user import User

router = APIRouter(tags=["forum"])
Kind = Literal["求助", "经验", "热点", "动态"]


class Draft(BaseModel):
    as_account: bool = False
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



PRIVATE = re.compile(r"1[3-9]\d{9}|\d{15,}|[\w.+-]+@[\w.-]+\.\w+|(?:https?://|www\.)|[0-9A-Z]{18}", re.I)


class ProfileEdit(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    bio: str = Field("", max_length=180)
    pixels: str | None = Field(None, max_length=102400)


class Subscription(BaseModel):
    active: bool


def image_url(encoded):
    # The browser crops and decodes. Only fixed-size RGB data crosses the API;
    # encode a fresh PNG without metadata, file names or user-supplied markup.
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        raw = b""
    if len(raw) != 160 * 160 * 3:
        raise HTTPException(422, "头像数据无效，请重新选择图片")

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))
    scan = b"".join(b"\0"+raw[i:i+480] for i in range(0,len(raw),480))
    png = (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB",160,160,8,2,0,0,0))
           + chunk(b"IDAT", zlib.compress(scan)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


def handle_for(user):
    if (user.phone or user.is_admin or not re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{2,31}",user.username)
            or re.search(r"\d{11}",user.username) or re.fullmatch(r"e[a-f0-9]{8}", user.username)):
        return "member-"+hashlib.sha256(("public:"+user.id).encode()).hexdigest()[:12]
    return user.username.lower()


def display(user, member):
    if not member and (user.phone or user.is_admin or handle_for(user)!=user.username.lower()):
        return "同业读者"
    if not user.display_name or PRIVATE.search(user.display_name):
        return member.handle if member else handle_for(user)
    return user.display_name


def activate(db, user):
    row = db.get(Member,user.id)
    if not row:
        row = Member(owner=user.id, handle=handle_for(user),name=display(user,None))
        db.add(row)
        db.flush()
    return row


def member_cards(db, owners, actor):
    following = set(db.scalars(select(Follow.target).where(Follow.follower==actor,Follow.target.in_(owners))))
    rows = db.execute(select(Member,User).join(User,User.id==Member.owner).where(
        Member.owner.in_(owners),User.is_active.is_(True)))
    return {u.id:dict(handle=m.handle,name=m.name,avatar=m.avatar,bio=m.bio,
                      mine=u.id==actor,following=u.id in following) for m,u in rows}


def find_member(db, handle):
    member = db.scalar(select(Member).join(User,User.id==Member.owner).where(
        Member.handle==handle.lower(), User.is_active.is_(True)))
    if not member:
        raise HTTPException(404,"该用户尚未开通社区主页或已停用")
    return member


def profile_info(db, user, member):
    owner = member.owner if member else user.id
    card = member_cards(db,[owner],user.id).get(owner) if member else None
    if not card:
        card = dict(handle=handle_for(user),name=display(user,None),avatar="",bio="",mine=True,following=False)
    count = lambda q: db.scalar(q) or 0
    published = select(Post.id).join(Signature,Signature.post==Post.id).where(
        Post.author==owner,Post.status=="visible",Post.parent.is_(None))
    return {**card,"active":bool(member),
        "posts":count(select(func.count()).select_from(published.subquery())),
        "likes":count(select(func.count()).select_from(Reaction).where(
            Reaction.kind=="helpful",Reaction.post.in_(published))),
        "followers":count(select(func.count()).select_from(Follow).join(User,User.id==Follow.follower)
                          .where(Follow.target==owner,User.is_active.is_(True))),
        "followingCount":count(select(func.count()).select_from(Follow).join(User,User.id==Follow.target)
                               .where(Follow.follower==owner,User.is_active.is_(True)))}


@router.get("/community/me")
def my_profile(user: CurrentUser, db: DB):
    return profile_info(db,user,db.get(Member,user.id))


@router.post("/community/me")
def save_profile(data: ProfileEdit,user: CurrentUser,db: DB):
    name,bio=data.name.strip(),data.bio.strip()
    if not name or re.search(r"[\x00-\x1f\u202a-\u202e\u2066-\u2069]",name) or PRIVATE.search(name+" "+bio):
        raise HTTPException(400,"请填写昵称，避免在公开资料中填写联系方式、证件号码或网址")
    if not user.is_admin and re.search("管理员|官方认证|税无遗策官方", name):
        raise HTTPException(400,"请使用个人昵称，避免冒充官方账号")
    row=activate(db,user)
    row.bio=bio
    row.name=name
    db.execute(update(User).where(User.id==user.id).values(display_name=name))
    if data.pixels is not None:
        if data.pixels:
            db.merge(Portrait(owner=user.id,data=image_url(data.pixels)))
            row.avatar=uid()
        else:
            db.execute(delete(Portrait).where(Portrait.owner==user.id))
            row.avatar=""
    db.commit()
    return profile_info(db,user,row)


@router.get("/community/avatar/{version}")
def avatar(version: str,user: CurrentUser,db: DB):
    url=db.scalar(select(Portrait.data).join(Member,Member.owner==Portrait.owner)
                  .join(User,User.id==Member.owner).where(Member.avatar==version,User.is_active.is_(True)))
    if not url:
        raise HTTPException(404,"头像已更新")
    return {"url":url}


@router.get("/community/member/{handle}")
def member_profile(handle:str,user: CurrentUser,db: DB):
    return profile_info(db,user,find_member(db,handle))


@router.post("/community/member/{handle}/follow")
def subscribe(handle:str,data:Subscription,user:CurrentUser,db:DB):
    target=find_member(db,handle)
    if target.owner==user.id:
        raise HTTPException(400,"不能关注自己")
    if data.active:
        activate(db,user)
    row=db.get(Follow,(user.id,target.owner))
    if data.active and not row:
        db.add(Follow(follower=user.id,target=target.owner))
    elif not data.active and row:
        db.delete(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if not db.get(Follow,(user.id,target.owner)):
            raise
    return profile_info(db,user,target)


@router.get("/community/people")
def people(user:CurrentUser,db:DB,handle:str="",scope:Literal["followers","following","search"]="search",
           q:str=Query("",max_length=80),offset:int=Query(0,ge=0)):
    stmt=select(Member.owner).join(User,User.id==Member.owner).where(User.is_active.is_(True))
    if scope=="search":
        term=q.strip().lstrip("@")
        if not term:
            return {"items":[],"more":False}
        stmt=stmt.where(or_(Member.handle.contains(term,autoescape=True),
                            User.display_name.contains(term,autoescape=True))).order_by(Member.handle)
    else:
        owner=find_member(db,handle).owner
        key,other=(Follow.target,Follow.follower) if scope=="followers" else (Follow.follower,Follow.target)
        stmt=stmt.join(Follow,other==Member.owner).where(key==owner).order_by(Follow.created.desc(),Member.handle)
    ids=list(db.scalars(stmt.offset(offset).limit(21)))
    cards=member_cards(db,ids[:20],user.id)
    return {"items":[cards[k] for k in ids[:20] if k in cards],"more":len(ids)>20}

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
    signed=set(db.scalars(select(Signature.post).where(Signature.post.in_(ids))))
    profiles=member_cards(db,list({p.author for p in rows if p.id in signed}),uid)
    return [dict(id=p.id, kind=p.kind, author=profiles[p.author]["name"] if p.id in signed and p.author in profiles else alias(p.author),
                 profile=profiles.get(p.author) if p.id in signed else None, mine=p.author == uid, title=p.title,
                 body=p.body, source=sources.get(p.source), created=iso(p.created), resolved=p.resolved,
                 replies=replies.get(p.id, 0), helpful=votes.get(p.id, 0),
                 reactions=[k for k in ("helpful", "bookmark", "report") if (p.id, k) in mine])
            for p in rows]


@router.get("/forum")
def feed(user: CurrentUser, db: DB, q: str = Query("", max_length=80), offset: int = Query(0, ge=0),
         kind: Kind | None = None, scope: Literal["all", "mine", "saved", "open", "following"] = "all",
         member: str = Query("",max_length=32)):
    stmt = select(Post).where(Post.parent.is_(None), Post.status == "visible")
    if member:
        target=find_member(db,member)
        stmt=stmt.join(Signature,Signature.post==Post.id).where(Post.author==target.owner)
    if scope == "following":
        stmt=stmt.where(exists().where(Signature.post==Post.id),
                        exists().where(Follow.follower==user.id, Follow.target==Post.author),
                        exists().where(User.id==Post.author,User.is_active.is_(True)))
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
    if len(body)<2 or (not payload.parent and payload.kind!="动态" and len(title)<4):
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
    if payload.as_account or db.get(Member,user.id):
        activate(db,user)
        db.flush()
        db.add(Signature(post=post.id))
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
