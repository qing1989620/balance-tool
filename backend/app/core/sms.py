"""短信验证码发送。

为什么要做成驱动：短信服务商的 API 形态差异很大，而"验证码登录"这条链路的
业务逻辑（限频、过期、一次性消费、审计）与服务商无关。把服务商隔离在这一个
文件里，换平台不影响 auth.py，也不影响前端。

驱动选择（SMS_PROVIDER）：
- none    未开通，接口直接报"未开通"，不静默成功
- mock    本地与演示用。验证码写服务端日志；仅当 SMS_DEV_MODE=true 时随响应返回
- http    通用 HTTP 网关（短信宝 / 互亿无线 / 自建转发等），POST JSON
- aliyun  阿里云短信 SendSms（RPC 签名）

安全红线：mock + SMS_DEV_MODE 只能用于本地。生产若开着 dev_mode，
等于把任意手机号的验证码公开返回。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import settings

logger = logging.getLogger("tax.sms")

# 演示/本地环境下固定用这个验证码，方便在没有短信通道时把流程走通
DEV_FIXED_CODE = "246810"


class SmsError(RuntimeError):
    """发送失败。message 直接面向用户，必须是中文。"""


def generate_code() -> str:
    if settings.sms_dev_mode:
        return DEV_FIXED_CODE
    # 6 位数字，用 secrets 避免可预测序列
    return f"{secrets.randbelow(1_000_000):06d}"


def _driver() -> str:
    return settings.sms_provider.strip().lower() or "none"


def send(phone: str, code: str) -> dict[str, object]:
    """发送验证码。返回 {provider, dev_code?}，失败抛 SmsError。"""
    driver = _driver()

    if driver == "mock":
        logger.warning("[SMS-MOCK] phone=%s code=%s（仅本地/演示可用）", phone, code)
        payload: dict[str, object] = {"provider": "mock"}
        # 双重条件：dev_mode 之外还要求 DEBUG=true。
        # 生产误开一个开关就把验证码回给调用方，等于谁都能登别人的号。
        if settings.sms_dev_mode and settings.debug:
            payload["dev_code"] = code
        elif settings.sms_dev_mode:
            logger.error("[SMS-MOCK] SMS_DEV_MODE 在非 DEBUG 环境被忽略：验证码只写日志，不随响应返回")
        return payload

    if driver == "http":
        _send_http(phone, code)
        return {"provider": "http"}

    if driver == "aliyun":
        _send_aliyun(phone, code)
        return {"provider": "aliyun"}

    raise SmsError("短信服务未开通，请联系管理员配置短信通道")


def _send_http(phone: str, code: str) -> None:
    """通用 HTTP 网关：把手机号、验证码、签名、模板号 POST 过去。

    网关地址与凭据从环境变量读（SMS_HTTP_URL / SMS_HTTP_TOKEN）。
    这样接"短信宝""互亿无线"这类 REST 接口时，不需要改代码。
    """
    url = settings.sms_http_url.strip()
    if not url:
        raise SmsError("短信网关地址未配置")

    body = json.dumps(
        {
            "phone": phone,
            "code": code,
            "sign": settings.sms_sign_name,
            "template": settings.sms_template_code,
            "ttl": settings.sms_code_ttl_seconds,
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if settings.sms_http_token:
        req.add_header("Authorization", f"Bearer {settings.sms_http_token}")

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:  # noqa: S310
            raw = resp.read().decode("utf-8", "ignore")
    except Exception as exc:  # noqa: BLE001
        logger.warning("[SMS-HTTP] 发送失败 phone=%s err=%s", phone, exc)
        raise SmsError("短信发送失败，请稍后重试") from exc

    # 网关只要回 2xx 就认为受理；具体报文差异太大，不做强校验
    logger.info("[SMS-HTTP] 已受理 phone=%s resp=%s", phone, raw[:120])


def _percent_encode(value: str) -> str:
    return urllib.parse.quote(str(value), safe="~")


def _send_aliyun(phone: str, code: str) -> None:
    """阿里云 SendSms（RPC 风格签名，HMAC-SHA1）。

    参考：https://help.aliyun.com/document_detail/101414.html
    只要配好 AccessKey、签名与模板号即可用；模板里验证码变量名固定为 ${code}。
    """
    if not (settings.sms_access_key_id and settings.sms_access_key_secret):
        raise SmsError("阿里云短信密钥未配置")
    if not (settings.sms_sign_name and settings.sms_template_code):
        raise SmsError("短信签名或模板号未配置")

    params: dict[str, str] = {
        "AccessKeyId": settings.sms_access_key_id,
        "Action": "SendSms",
        "Format": "JSON",
        "PhoneNumbers": phone,
        "RegionId": "cn-hangzhou",
        "SignName": settings.sms_sign_name,
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": uuid.uuid4().hex,
        "SignatureVersion": "1.0",
        "TemplateCode": settings.sms_template_code,
        "TemplateParam": json.dumps({"code": code}, separators=(",", ":")),
        "Timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "Version": "2017-05-25",
    }

    canonical = "&".join(
        f"{_percent_encode(k)}={_percent_encode(params[k])}" for k in sorted(params)
    )
    string_to_sign = f"GET&{_percent_encode('/')}&{_percent_encode(canonical)}"
    digest = hmac.new(
        f"{settings.sms_access_key_secret}&".encode(),
        string_to_sign.encode(),
        hashlib.sha1,
    ).digest()
    params["Signature"] = base64.b64encode(digest).decode()

    query = "&".join(f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in params.items())
    url = f"https://dysmsapi.aliyuncs.com/?{query}"

    try:
        with urllib.request.urlopen(url, timeout=8) as resp:  # noqa: S310
            data = json.loads(resp.read().decode("utf-8", "ignore"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("[SMS-ALIYUN] 请求失败 phone=%s err=%s", phone, exc)
        raise SmsError("短信发送失败，请稍后重试") from exc

    if str(data.get("Code")) != "OK":
        logger.warning("[SMS-ALIYUN] 业务失败 phone=%s resp=%s", phone, data)
        raise SmsError("短信发送失败，请稍后重试")


def ttl_deadline() -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=settings.sms_code_ttl_seconds)


def now() -> datetime:
    return datetime.now(timezone.utc)


def cooldown_left(last_sent_at: datetime | None) -> int:
    """距下次允许发送还有多少秒，0 表示可以发。"""
    if last_sent_at is None:
        return 0
    if last_sent_at.tzinfo is None:
        last_sent_at = last_sent_at.replace(tzinfo=timezone.utc)
    elapsed = (now() - last_sent_at).total_seconds()
    left = settings.sms_resend_interval_seconds - int(elapsed)
    return max(0, left)


def monotonic_ms() -> int:
    return int(time.monotonic() * 1000)
