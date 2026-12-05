"""政策原文自动检测（定时任务入口）。

用法（backend/ 目录下）：
    python ../scripts/policy_watch_cron.py            # 抓一次、比对、写状态
    python ../scripts/policy_watch_cron.py --quiet    # 只在有变化时输出

由 systemd timer 每天跑一次（见 DEPLOY.md）。只写 policy_watch_state.json，
不改基线、不改规则库——原文变了要人来看。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from engine import policy_watch  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="政策原文自动检测")
    parser.add_argument("--quiet", action="store_true", help="无变化时不输出细节")
    parser.add_argument("--timeout", type=int, default=20, help="单页抓取超时（秒）")
    args = parser.parse_args()

    result = policy_watch.auto_check(timeout=args.timeout)

    has_change = bool(result["changed"] or result["added"] or result["removed"])
    if args.quiet and not has_change:
        print(result["verdict"])
        return 0

    print(f"检测时间 {result['last_run_at']}，抓取 {result['documents']} 份，失败 {len(result['errors'])} 份")
    for row in result["changed"]:
        print(f"  [变更] {row['id']} 字符 {row['old_chars']} → {row['new_chars']}  {row['url']}")
    for row in result["added"]:
        print(f"  [新增] {row['id']}")
    for row in result["removed"]:
        print(f"  [移除] {row['id']}")
    for row in result["errors"]:
        print(f"  [失败] {row['id']} {row['error']}")
    print(result["verdict"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
