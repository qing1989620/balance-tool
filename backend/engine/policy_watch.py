"""政策原文变更检测。

为什么需要：政策修订不会主动通知任何人。用户只关心"我依据的那条有没有变"，
平台能做的是——每次重新采集原文后，比对内容哈希，把变化摆出来。

基线（baseline）存的是上一次人工确认过的 sha256；index.json 每次抓取都会更新。
两者不一致 = 原文变了，需要重新人工核验后再更新规则库。

刻意不做的事：**不自动改规则库**。原文变化不等于口径变化（可能只是排版、
错别字修正），自动改规则会造成"看起来更新了、其实改错了"。这里只报警。
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"
CORPUS_INDEX = DATA / "policies_corpus" / "index.json"
BASELINE = DATA / "policy_baseline.json"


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
