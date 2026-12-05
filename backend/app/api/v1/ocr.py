"""扫描录入：上传图片 → 识别文字 → 解析成字段建议。

设计上刻意"只到建议为止"：接口不写档案，也不猜数值。
返回里带原文与每项的行内片段，用户自己核对后在前端点"填入"。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core import ocr
from app.core.config import settings
from engine import ocr_parse

router = APIRouter(prefix="/ocr", tags=["ocr"])

_ALLOWED = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/bmp"}


@router.get("/status")
def status() -> dict[str, Any]:
    return {
        "enabled": ocr.enabled(),
        "provider": ocr.provider(),
        "max_bytes": settings.ocr_max_bytes,
        "note": "未开通时请用账号密码登录后台录入，或联系管理员配置 OCR 通道",
    }


@router.post("/extract")
async def extract(file: UploadFile = File(...)) -> dict[str, Any]:
    if not ocr.enabled():
        raise HTTPException(status_code=503, detail="文字识别服务尚未开通，请先手动填写")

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
    return {
        "provider": result["provider"],
        "text": result["text"],
        "parsed": parsed,
    }
