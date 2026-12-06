"""规则变更 diff 与回归报告。

用法：
    python scripts/rule_diff.py --write-baseline   # 人工确认当前规则后建立基线
    python scripts/rule_diff.py                    # 与基线比较，写 rule_diff.json
    python scripts/rule_diff.py --check            # 有变更时退出码 1，用于 CI/提交前检查

只做三件事：读当前规则、和基线比较、输出变更路径。
不自动改规则、不自动跑测试；规则变化后仍需人工核验并跑 pytest。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from engine.rules import RULE_SET_NAMES, diff_rule_sets, load_rule_set, rule_versions  # noqa: E402

BASELINE = ROOT / "backend" / "data" / "rule_baseline.json"
REPORT = ROOT / "backend" / "data" / "rule_diff.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def snapshot() -> dict:
    """当前规则集的完整快照；存 raw 是为了下次能做路径级 diff。"""
    return {
        "created_at": _now(),
        "rule_sets": {
            name: {
                "version": rule_set.version,
                "effective_from": rule_set.effective_from.isoformat(),
                "effective_to": rule_set.effective_to.isoformat() if rule_set.effective_to else None,
                "checksum": rule_set.checksum,
                "raw": rule_set.raw,
            }
            for name in RULE_SET_NAMES
            for rule_set in [load_rule_set(name)]
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="规则版本 diff 与回归报告")
    parser.add_argument("--write-baseline", action="store_true", help="把当前规则写成新基线")
    parser.add_argument("--check", action="store_true", help="有变更时返回退出码 1")
    args = parser.parse_args()

    current = snapshot()

    if args.write_baseline:
        BASELINE.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"已写入基线：{BASELINE}")
        print(f"规则集：{', '.join(RULE_SET_NAMES)}")
        return 0

    if not BASELINE.exists():
        print(f"基线不存在：{BASELINE}")
        print("先运行：python scripts/rule_diff.py --write-baseline")
        return 2

    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    baseline_sets = baseline.get("rule_sets") or {}
    changed: list[dict] = []

    for name in RULE_SET_NAMES:
        old = baseline_sets.get(name)
        new = current["rule_sets"][name]
        if old is None:
            changed.append(
                {
                    "name": name,
                    "old_version": None,
                    "new_version": new["version"],
                    "changes": [{"path": "$", "kind": "added", "before": None, "after": "整份规则集"}],
                }
            )
            continue
        if old.get("checksum") == new.get("checksum"):
            continue
        changes = diff_rule_sets(old.get("raw") or {}, new["raw"])
        changed.append(
            {
                "name": name,
                "old_version": old.get("version"),
                "new_version": new["version"],
                "checksum_before": old.get("checksum"),
                "checksum_after": new.get("checksum"),
                "changes": changes,
            }
        )

    report = {
        "generated_at": _now(),
        "baseline_created_at": baseline.get("created_at"),
        "changed": changed,
        "rule_sets": rule_versions(),
        "regression": {
            "command": "pytest -q",
            "required": bool(changed),
            "rule_sets": [item["name"] for item in changed],
            "note": "规则变化必须人工核验 + 跑回归；本脚本不自动改规则、不自动执行测试。",
        },
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if not changed:
        print("规则与基线一致。")
    else:
        print(f"检测到 {len(changed)} 份规则集变更：")
        for item in changed:
            print(f"  - {item['name']}: {item['old_version']} -> {item['new_version']}，{len(item['changes'])} 处")
            for change in item["changes"][:12]:
                print(f"      {change['kind']:7} {change['path']}")
            if len(item["changes"]) > 12:
                print(f"      ... 共 {len(item['changes'])} 处，详见 {REPORT}")
        print(f"\n报告：{REPORT}")
        print("请人工核验后运行：pytest -q")

    if args.check and changed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
