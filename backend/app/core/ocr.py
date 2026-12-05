"""OCR 文字识别的服务商适配。

和短信一样，把服务商隔离在一个文件里：识别结果怎么用（解析成哪些字段、
要不要用户确认）属于业务逻辑，与"调哪家 API"无关。

驱动（OCR_PROVIDER）：
- none    未开通，接口明确报"未开通"，不静默返回空串
- baidu   百度智能云 OCR（通用文字识别·高精度版），OAuth token 缓存
- http    通用网关：POST base64 图片，期望回 {"text": "..."}

为什么默认百度：token 是 OAuth client_credentials，一次取到可复用 29 天，
签名逻辑比 TC3-HMAC-SHA256 简单得多，出错面小。换成腾讯云只需加一个分支。

为什么没有 mock 驱动：识别结果会直接变成用户档案里的数字建议，一条假票据
就能让整套测算建立在虚构数据上。演示要用示例，走 frontend 的 DemoModal
（标注"演示示例"且不写档案）；测试要固定输入，走 tests/fixtures 下的夹具文本。
生产可达路径里不允许出现任何虚构票据。
"""

from __future__ import annotations

import base64
import json
import logging
import time
import urllib.parse
import urllib.request

from app.core.config import settings

logger = logging.getLogger("tax.ocr")

_BAIDU_TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
_BAIDU_OCR_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic"

# 进程内缓存：token 有效期 30 天，取一次够用很久
_token_cache: dict[str, object] = {"token": "", "expires_at": 0.0}


class OcrError(RuntimeError):
    """识别失败。message 面向用户，中文。"""


# 已下线的驱动名。老配置里若还留着，按"未开通"处理并提示，
# 而不是悄悄降级成一个看起来能用的假识别通道。
_RETIRED = {"mock"}


def provider() -> str:
    name = (settings.ocr_provider or "").strip().lower() or "none"
    if name in _RETIRED:
        logger.warning(
            "[OCR] OCR_PROVIDER=%s 已下线（不提供任何虚构识别结果），按未开通处理", name
        )
        return "none"
    return name


def enabled() -> bool:
    return provider() not in {"", "none"}


def extract_text(image_bytes: bytes, filename: str = "") -> dict[str, object]:
    """识别图片里的文字。返回 {text, provider, lines}。"""
    driver = provider()

    if not image_bytes:
        raise OcrError("图片是空的，请重新上传")

    limit = settings.ocr_max_bytes
    if len(image_bytes) > limit:
        raise OcrError(f"图片过大（{len(image_bytes) // 1024} KB），请压缩到 {limit // 1024} KB 以内")

    if driver == "baidu":
        text = _baidu_ocr(image_bytes)
    elif driver == "http":
        text = _http_ocr(image_bytes)
    else:
        raise OcrError("文字识别服务未开通，请联系管理员配置 OCR 通道")

    return {
        "text": text,
        "provider": driver,
        "lines": len([l for l in text.splitlines() if l.strip()]),
    }


def _baidu_token() -> str:
    now = time.time()
    if _token_cache["token"] and float(_token_cache["expires_at"]) > now + 60:
        return str(_token_cache["token"])

    if not (settings.ocr_baidu_api_key and settings.ocr_baidu_secret_key):
        raise OcrError("百度 OCR 的 API Key / Secret Key 未配置")

    query = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": settings.ocr_baidu_api_key,
            "client_secret": settings.ocr_baidu_secret_key,
        }
    )
    try:
        with urllib.request.urlopen(f"{_BAIDU_TOKEN_URL}?{query}", timeout=10) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("[OCR-BAIDU] 取 token 失败: %s", exc)
        raise OcrError("识别服务鉴权失败，请检查密钥") from exc

    token = str(data.get("access_token") or "")
    if not token:
        logger.warning("[OCR-BAIDU] 取 token 返回异常: %s", str(data)[:200])
        raise OcrError("识别服务鉴权失败，请检查密钥")

    _token_cache["token"] = token
    _token_cache["expires_at"] = now + float(data.get("expires_in") or 2592000)
    return token


def _baidu_ocr(image_bytes: bytes) -> str:
    token = _baidu_token()
    body = urllib.parse.urlencode(
        {
            "image": base64.b64encode(image_bytes).decode(),
            "language_type": "CHN_ENG",
            "detect_direction": "true",
        }
    ).encode("utf-8")

    req = urllib.request.Request(f"{_BAIDU_OCR_URL}?access_token={token}", data=body, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("[OCR-BAIDU] 识别请求失败: %s", exc)
        raise OcrError("识别失败，请稍后重试") from exc

    if data.get("error_code"):
        logger.warning("[OCR-BAIDU] 业务错误: %s", str(data)[:200])
        raise OcrError("识别失败：图片不清晰或格式不支持，请换一张")

    words = [item.get("words", "") for item in data.get("words_result", [])]
    return "\n".join(w for w in words if w)


def _http_ocr(image_bytes: bytes) -> str:
    url = (settings.ocr_http_url or "").strip()
    if not url:
        raise OcrError("OCR 网关地址未配置")
    body = json.dumps({"image_base64": base64.b64encode(image_bytes).decode()}).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if settings.ocr_http_token:
        req.add_header("Authorization", f"Bearer {settings.ocr_http_token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("[OCR-HTTP] 失败: %s", exc)
        raise OcrError("识别失败，请稍后重试") from exc
    text = str(data.get("text") or "")
    if not text:
        raise OcrError("识别结果为空，请换一张更清晰的图片")
    return text
