"""重新生成政策变更基线。

用法（在 backend/ 目录）：
    python ../scripts/policy_watch.py --check     # 只看差异，不动基线
    python ../scripts/policy_watch.py --confirm   # 确认"已核对"，把当前语料设为基线

为什么单独一个脚本而不是接口：更新基线等于声明"这批原文我核验过了"，
属于人工动作，不该被一次点击顺手改掉。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from engine import policy_watch  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="政策原文变更检测")
    parser.add_argument("--check", action="store_true", help="只输出差异")
    parser.add_argument("--confirm", action="store_true", help="确认当前语料为新基线")
    parser.add_argument("--note", default="", help="基线备注，写进基线文件")
    args = parser.parse_args()

    if args.confirm:
        index = policy_watch.load_index()
        baseline = policy_watch.build_baseline(index, note=args.note)
        policy_watch.BASELINE.write_text(
            json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"基线已更新：{len(baseline['items'])} 份，写入 {policy_watch.BASELINE}")
        return

    result = policy_watch.diff()
    print(f"语料 {result['documents']} 份，基线建立于 {result['baseline_created_at']}")
    print(f"未变 {result['unchanged']} 份，变更 {len(result['changed'])}，新增 {len(result['added'])}，移除 {len(result['removed'])}")
    for row in result["changed"]:
        print(f"  [变更] {row['id']} {row['title']}  字符 {row['old_chars']} → {row['new_chars']}")
    for row in result["added"]:
        print(f"  [新增] {row['id']} {row['title']}")
    for row in result["removed"]:
        print(f"  [移除] {row['id']} {row['title']}")
    print(result["verdict"])


if __name__ == "__main__":
    main()
