"""Key storage is private to the ops agent. Customer applications retain their own key."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from fastapi import HTTPException

from app.core.config import settings

ROOT = Path(os.getenv("TAX_STUDIO_DIR", str(Path.home() / ".tax-studio") if os.name == "nt" else "/opt/tax-data/studio"))
BUDGETS = (8000, 16000, 32000, 64000, 128000, 256000, 512000, 1000000)


def key():
    file = ROOT / "deepseek.key"
    if file.is_file():
        return file.read_text(encoding="utf8").strip()
    if (settings.llm_provider.lower() == "deepseek" and
            settings.llm_base_url.rstrip("/") in ("https://api.deepseek.com", "https://api.deepseek.com/v1")):
        return settings.llm_api_key.strip()
    return ""


def balance(secret):
    if not secret:
        raise HTTPException(400, "尚未配置 DeepSeek Key")
    try:
        r = httpx.get("https://api.deepseek.com/user/balance", timeout=8, trust_env=False,
                      headers={"Authorization": "Bearer " + secret})
        if r.status_code in (401, 403):
            raise HTTPException(400, "DeepSeek 拒绝此 Key，请核对后再试")
        r.raise_for_status()
        data = r.json()
        return [{"currency": x["currency"], "total": x["total_balance"], "grant": x["granted_balance"],
                 "paid": x["topped_up_balance"]} for x in data["balance_infos"]]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(502, "暂时无法向 DeepSeek 核验余额") from exc


def replace_key(secret):
    ROOT.mkdir(exist_ok=True, parents=True, mode=0o700)
    target = ROOT / "deepseek.key"
    if secret is None:
        target.unlink(missing_ok=True)
        return
    if not secret.isascii() or not secret.isprintable() or not 12 <= len(secret) <= 256 or " " in secret:
        raise HTTPException(400, "Key 格式不正确")
    balance(secret)
    with NamedTemporaryFile(dir=ROOT, delete=False) as tmp:
        tmp.write(secret.encode("ascii"))
    os.replace(tmp.name, target)
