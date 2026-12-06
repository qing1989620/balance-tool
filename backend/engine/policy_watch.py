"""政策原文变更检测。

为什么需要：政策修订不会主动通知任何人。用户只关心"我依据的那条有没有变"，
平台能做的是——每次重新采集原文后，比对内容哈希，把变化摆出来。

基线（baseline）存的是上一次人工确认过的 sha256；index.json 每次抓取都会更新。
两者不一致 = 原文变了，需要重新人工核验后再更新规则库。

刻意不做的事：**不自动改规则库**。原文变化不等于口径变化（可能只是排版、
错别字修正），自动改规则会造成"看起来更新了、其实改错了"。这里只报警。
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"
CORPUS_INDEX = DATA / "policies_corpus" / "index.json"
BASELINE = DATA / "policy_baseline.json"
# 自动检测的"上次结果"。刻意与基线分开：
# 基线是人工核验过的口径依据，自动检测只是"跟上次比有没有动"，两者不能混。
STATE = DATA / "policy_watch_state.json"

_UA = "Mozilla/5.0 (compatible; tax-credit-agent policy-watch)"

# 正文抽取：够用的启发式。指纹只用于自我比对，
# 不要求与采集脚本一致（那需要完全相同的解析链，反而更脆）。
_STRIP_BLOCKS = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>", re.S | re.I)
_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"[ \t\r\f\v\u3000]+")
_BLANKS = re.compile(r"\n{2,}")


def fetch_signature(url: str, timeout: int = 20) -> dict[str, Any]:
    """抓一个页面，返回正文指纹。失败抛异常，由调用方记录。"""
    req = urllib.request.Request(url, headers={"User-Agent": _UA})  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"

    html = raw.decode(charset, "ignore")
    text = _STRIP_BLOCKS.sub(" ", html)
    text = _TAGS.sub("\n", text)
    text = _SPACES.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n") if line.strip())
    text = _BLANKS.sub("\n", text)

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return {"sha256_16": digest, "chars": len(text), "fetched_at": _now()}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state() -> dict[str, Any]:
    if not STATE.exists():
        return {"last_run_at": None, "items": {}, "history": []}
    return json.loads(STATE.read_text(encoding="utf-8"))


def _save_state(state: dict[str, Any]) -> None:
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_index() -> list[dict[str, Any]]:
    return json.loads(CORPUS_INDEX.read_text(encoding="utf-8"))


def load_baseline() -> dict[str, Any]:
    if not BASELINE.exists():
        return {"created_at": None, "items": {}}
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def build_baseline(index: list[dict[str, Any]], note: str = "") -> dict[str, Any]:
    """用当前语料生成基线（确认"我核对过这些版本"）。"""
    return {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": note or "以当前采集结果为本轮核验基线",
        "items": {
            item["id"]: {
                "title": item["title"],
                "sha256_16": item["sha256_16"],
                "fetched_at": item.get("fetched_at", ""),
                "chars": item.get("chars", 0),
            }
            for item in index
        },
    }


def diff(index: list[dict[str, Any]] | None = None, baseline: dict[str, Any] | None = None) -> dict[str, Any]:
    """比对当前语料与基线，返回 变更 / 新增 / 移除。"""
    index = index if index is not None else load_index()
    baseline = baseline if baseline is not None else load_baseline()
    base_items: dict[str, Any] = baseline.get("items") or {}

    changed: list[dict[str, Any]] = []
    added: list[dict[str, Any]] = []
    unchanged = 0

    for item in index:
        old = base_items.get(item["id"])
        if old is None:
            added.append(
                {
                    "id": item["id"],
                    "title": item["title"],
                    "chars": item.get("chars", 0),
                    "fetched_at": item.get("fetched_at", ""),
                }
            )
            continue
        if old.get("sha256_16") != item["sha256_16"]:
            changed.append(
                {
                    "id": item["id"],
                    "title": item["title"],
                    "old_sha": old.get("sha256_16"),
                    "new_sha": item["sha256_16"],
                    "old_chars": old.get("chars", 0),
                    "new_chars": item.get("chars", 0),
                    "char_delta": int(item.get("chars", 0)) - int(old.get("chars", 0) or 0),
                    "fetched_at": item.get("fetched_at", ""),
                }
            )
        else:
            unchanged += 1

    current_ids = {item["id"] for item in index}
    removed = [{"id": pid, "title": v.get("title", "")} for pid, v in base_items.items() if pid not in current_ids]

    total_changes = len(changed) + len(added) + len(removed)
    return {
        "baseline_created_at": baseline.get("created_at"),
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "documents": len(index),
        "unchanged": unchanged,
        "changed": changed,
        "added": added,
        "removed": removed,
        "total_changes": total_changes,
        "verdict": (
            "原文与基线一致，可以继续沿用当前规则库"
            if total_changes == 0
            else f"检测到 {total_changes} 处原文变化，需人工重新核验后再更新规则库"
        ),
        "note": "只报警、不改规则库：原文变化不等于口径变化，自动改规则会把错的口径带上线。",
    }


def auto_check(urls: dict[str, str] | None = None, timeout: int = 20) -> dict[str, Any]:
    """自动检测：抓原文、算指纹、与上次结果比对。

    urls 是 {doc_id: url}，默认从语料索引取。首次运行只建立快照、不报变更；
    之后每次与上一次的快照比——"自上次检测以来说明有没有动过"。
    只看自己两次快照之间的差异，不去猜与人工基线的字符级对应关系。
    """
    if urls is None:
        urls = {item["id"]: item.get("url", "") for item in load_index()}

    state = load_state()
    previous: dict[str, Any] = state.get("items") or {}

    current: dict[str, Any] = {}
    changed: list[dict[str, Any]] = []
    added: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for doc_id, url in urls.items():
        if not url:
            errors.append({"id": doc_id, "error": "索引里没有 url"})
            continue
        try:
            sig = fetch_signature(url, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            errors.append({"id": doc_id, "error": str(exc)[:160]})
            continue

        current[doc_id] = {**sig, "url": url}
        old = previous.get(doc_id)
        if old is None:
            if previous:
                added.append({"id": doc_id, "chars": sig["chars"]})
            continue
        if old.get("sha256_16") != sig["sha256_16"]:
            changed.append(
                {
                    "id": doc_id,
                    "old_sha": old.get("sha256_16"),
                    "new_sha": sig["sha256_16"],
                    "old_chars": old.get("chars", 0),
                    "new_chars": sig["chars"],
                    "char_delta": int(sig["chars"]) - int(old.get("chars") or 0),
                    "url": url,
                }
            )

    removed = [
        {"id": doc_id, "url": v.get("url", "")}
        for doc_id, v in previous.items()
        if doc_id not in current and doc_id not in {e["id"] for e in errors}
    ]

    first_run = not previous
    result = {
        "last_run_at": _now(),
        "first_run": first_run,
        "documents": len(current),
        "changed": changed,
        "added": added,
        "removed": removed,
        "errors": errors,
        "verdict": (
            "首次自动检测已建立快照，下次运行开始比对"
            if first_run
            else (
                f"{len(errors)} 份抓取失败，已保留上次快照；其余原文无变化"
                if errors and not (changed or added or removed)
                else (
                    "自上次检测以来原文无变化"
                    if not (changed or added or removed)
                    else f"自上次检测以来有 {len(changed) + len(added) + len(removed)} 处变化，需人工核验"
                )
            )
        ),
    }

    # 抓取失败时 current 里没有该文档；不能直接用 current 覆盖，
    # 否则一次网络抖动就会把上一份快照冲掉，下次运行被误判为“首次运行”。
    # 只移除“明确不在 urls 里”的文档，失败项保留旧快照。
    merged = {**previous, **current}
    for item in removed:
        merged.pop(item["id"], None)
    state["items"] = merged
    state["last_run_at"] = result["last_run_at"]
    history = state.get("history") or []
    history.insert(
        0,
        {
            "at": result["last_run_at"],
            "documents": len(current),
            "changed": len(changed),
            "added": len(added),
            "removed": len(removed),
            "errors": len(errors),
        },
    )
    state["history"] = history[:30]
    _save_state(state)
    return result


def auto_status() -> dict[str, Any]:
    """给接口用的自动检测现状：最近一次时间、变化数、历史。"""
    state = load_state()
    history = state.get("history") or []
    latest = history[0] if history else None
    return {
        "last_run_at": state.get("last_run_at"),
        "last_summary": latest,
        "history": history[:7],
        "documents": len(state.get("items") or {}),
        "has_alert": bool(latest and (latest.get("changed") or latest.get("added") or latest.get("removed"))),
    }
