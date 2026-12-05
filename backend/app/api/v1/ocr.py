"""扫描录入：上传图片 → 识别文字 → 解析成字段建议。

设计上刻意"只到建议为止"：接口不写档案，也不猜数值。
返回里带原文与每项的行内片段，用户自己核对后在前端点"填入"。

识别要花服务商额度（百度免费额度 1000 次/月），所以 /extract 必须登录后调用，
并按用户限每日次数——否则公网任何人都能把全站共享的额度刷光。
/status 保持公开：只吐通不通，不花额度。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth_deps import CurrentUser
from app.core import ocr
from app.core.config import settings
from app.core.db import get_db
from app.models.user import AuditLog
from engine import ocr_parse

router = APIRouter(prefix="/ocr", tags=["ocr"])

_ALLOWED = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/bmp"}

# 单用户每日识别次数上限。免费额度全站共享，一个人刷爆等于所有人都用不了。
DAILY_LIMIT_PER_USER = 30
_ACTION = "ocr_extract"


def _used_today(db: Session, user_id: str) -> int:
    """今日已识别次数。

    日期在 Python 侧比对，不在 SQL 里比字符串：SQLite 存的是无时区 datetime，
    不同写入路径格式未必一致，字符串比较会误判。
    """
    since = datetime.now(timezone.utc) - timedelta(days=2)
    rows = db.execute(
        select(AuditLog.created_at).where(
            AuditLog.user_id == user_id,
            AuditLog.action == _ACTION,
            AuditLog.created_at >= since.replace(tzinfo=None),
        )
    ).scalars()

    today = datetime.now(timezone.utc).date()
    count = 0
    for ts in rows:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if ts.date() == today:
            count += 1
    return count


@router.get("/status")
def status() -> dict[str, Any]:
    return {
        "enabled": ocr.enabled(),
        "provider": ocr.provider(),
        "max_bytes": settings.ocr_max_bytes,
        "daily_limit": DAILY_LIMIT_PER_USER,
        "note": "未开通时请用账号密码登录后台录入，或联系管理员配置 OCR 通道",
    }


@router.post("/extract")
async def extract(
    request: Request,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
) -> dict[str, Any]:
    if not ocr.enabled():
        raise HTTPException(status_code=503, detail="文字识别服务尚未开通，请先手动填写")

    used = _used_today(db, user.id)
    if used >= DAILY_LIMIT_PER_USER:
        raise HTTPException(
            status_code=429,
            detail=f"今天的识别次数已用完（每日 {DAILY_LIMIT_PER_USER} 次），可明天再试或手动填写",
        )

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in _ALLOWED:
        raise HTTPException(status_code=400, detail="只支持 PNG / JPG / WEBP / BMP 图片")

    # 多读 1 字节即可判断是否超限，避免把超大文件整个读进内存
    data = await file.read(settings.ocr_max_bytes + 1)
    if len(data) > settings.ocr_max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"图片超过 {settings.ocr_max_bytes // 1024 // 1024} MB，请压缩后再上传",
        )

    try:
        result = ocr.extract_text(data, file.filename or "")
    except ocr.OcrError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    parsed = ocr_parse.parse(result["text"])

    ip = (request.client.host if request.client else "")[:45]
    db.add(
        AuditLog(
            user_id=user.id,
            action=_ACTION,
            detail=f"file={file.filename or '-'}"[:200],
            ip=ip,
        )
    )
    db.commit()

    return {
        "provider": result["provider"],
        "text": result["text"],
        "parsed": parsed,
        "quota": {"used_today": used + 1, "daily_limit": DAILY_LIMIT_PER_USER},
    }
