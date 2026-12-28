"""公开的日报与检索接口。仅提供短摘和原始出处。"""
import json
import re
from datetime import date, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.daily import CHANNELS, today
from app.models.desk import Issue, Source

router = APIRouter(prefix="/reader", tags=["reader"])
DB = Annotated[Session, Depends(get_db)]


def iso(stamp):
    return (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)).isoformat()


def brief(item):
    text = item.excerpt
    text = re.sub(r"^\d{4}年\d+月\d+日 来源：财政部新闻办公室\s*", "", text)
    end = text.find("。", 30, 106)
    summary = text[:end+1] if end != -1 else text[:96] + ("…" if len(text) > 96 else "")
    return dict(id=item.id, title=item.title, publisher=item.publisher, url=item.url,
                category=item.category, published=str(item.published), collected=iso(item.collected),
                summary=summary)


@router.get("/daily")
def daily(db: DB, day: date | None = None):
    dates = db.scalars(select(Issue.day).order_by(Issue.day.desc()).limit(90)).all()
    current = db.get(Issue, day or dates[0]) if dates else None
    if day and not current:
        raise HTTPException(404, "未找到这期日报")
    count = db.scalar(select(func.count()).select_from(Source))
    info = dict(dates=dates, total=count, today=today(), channels_total=len(CHANNELS))
    if not current:
        return dict(**info, issue=None)
    ids = json.loads(current.articles)
    by_id = {item.id: brief(item) for item in db.scalars(select(Source).where(Source.id.in_(ids)))}
    return dict(**info, issue=dict(day=current.day, created=iso(current.created), added=current.new_count,
        channels=current.channels, study=json.loads(current.study),
        articles=[by_id[i] for i in ids if i in by_id]))


@router.get("/archive")
def archive(db: DB, q: str = Query("", max_length=80), offset: int = Query(0, ge=0), category: str = Query("", max_length=16)):
    stmt = select(Source)
    for term in q.split()[:5]:
        stmt = stmt.where(or_(Source.title.contains(term, autoescape=True), Source.excerpt.contains(term, autoescape=True),
                              Source.publisher.contains(term, autoescape=True)))
    if category:
        stmt = stmt.where(Source.category == category)
    rows = db.scalars(stmt.order_by(Source.published.desc(), Source.id).offset(offset).limit(13)).all()
    return dict(items=[brief(item) for item in rows[:12]], more=len(rows) > 12)


@router.get("/source/{source_id}")
def source(source_id: str, db: DB):
    item = db.get(Source, source_id)
    if not item:
        raise HTTPException(404, "资料不存在")
    return brief(item)


def related(db, question):
    """中文关键词检索。只检索入库的原始资料，不包含机器生成案例或用户帖子。"""
    terms = re.findall("大病医疗|增值税|留抵退税|离境退税|消费税|专项附加扣除|缴费信用|纳税信用|"
                       "发票|捐赠|社保|退税|税前扣除|房产税|税收优惠|企业所得税|个人所得税|汇算|养老|研发费用|车辆购置税", question)
    title = re.search("《(.{3,240})》", question)
    terms = list(dict.fromkeys(([title[1]] if title else []) + terms))[:6]
    if not terms:
        # 支持具体文件标题和不在词表内的短查询，例如“代持股权”。
        plain = re.sub(r"^(请问|关于)|[？?。、！\s]+$", "", question.strip())
        if 3 <= len(plain) <= 60:
            terms = [plain]
        else:
            return []
    stmt = select(Source).where(or_(*[or_(Source.title.contains(t, autoescape=True),
                                            Source.excerpt.contains(t, autoescape=True)) for t in terms]))
    rows = db.scalars(stmt.order_by(Source.published.desc()).limit(80)).all()
    def score(row):
        weight = sum((4 if term in row.title else 1 if term in row.excerpt else 0) for term in terms)
        return (row.title in question, weight, row.category == "政策文件", row.published)
    return sorted(rows, key=score, reverse=True)[:3]
