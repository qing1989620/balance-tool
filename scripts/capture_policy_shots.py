"""抓取 12 条政策的官方页面截图，裁切压制成卡片配图。

用本机 Edge 的 headless 模式，不引入额外依赖；
图片统一裁成 4:3、宽 720，JPEG 质量 78，单张控制在 100KB 内。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
EDGE = next((p for p in EDGE_CANDIDATES if Path(p).exists()), None)

OUT = ROOT / "frontend" / "public" / "policies"
RAW = Path(__file__).resolve().parent / "_raw"
OUT.mkdir(parents=True, exist_ok=True)
RAW.mkdir(parents=True, exist_ok=True)

# (id, url) —— 与 policies.ts 一一对应
TARGETS = [
    ("b-01", "https://www.chinatax.gov.cn/chinatax/n810219/n810724/c5240873/content.html"),
    ("b-02", "https://shanghai.chinatax.gov.cn/zzzb/zcwj/202508/t477459.html"),
    ("b-04", "https://www.gov.cn/gongbao/2024/issue_11466/202407/content_6963173.html"),
    ("b-05", "https://szs.mof.gov.cn/zt/mlqd_8464/2013yljfcs/202303/t20230327_3874898.htm"),
    ("b-06", "https://www.gov.cn/zhengce/zhengceku/202308/content_6900595.htm"),
    ("c-04", "https://rsj.huizhou.gov.cn/ywzt/shbz/sbtzgg/content/post_5904579.html"),
    ("c-06", "https://www.gaoping.gov.cn/zwgk/wgk/fwgk/hmhqzcybt/hmzczn/202611/t20261125_2377498.html"),
    ("b-03", "https://shanxi.chinatax.gov.cn/hdjl/detail/sx-11400-519-54775"),
]


def shoot(pid: str, url: str) -> Path | None:
    raw = RAW / f"{pid}.png"
    if raw.exists() and raw.stat().st_size > 20_000:
        return raw
    if EDGE is None:
        print("找不到 Edge", file=sys.stderr)
        return None
    cmd = [
        EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--no-first-run", "--disable-extensions",
        "--window-size=1280,1500",
        f"--screenshot={raw}", url,
    ]
    try:
        subprocess.run(cmd, timeout=60, capture_output=True)
    except subprocess.TimeoutExpired:
        print(f"  {pid} 超时")
        return None
    return raw if raw.exists() and raw.stat().st_size > 20_000 else None


def main() -> None:
    from PIL import Image

    for pid, url in TARGETS:
        raw = shoot(pid, url)
        if raw is None:
            print(f"{pid}: 抓取失败")
            continue
        im = Image.open(raw).convert("RGB")
        w, h = im.size
        # 跳过站点头部，取正文区域；底部留白也裁掉
        top = min(int(h * 0.16), 260)
        bottom = min(h, top + 940)
        im = im.crop((0, top, w, bottom))
        # 统一成 4:3
        target_ratio = 4 / 3
        cw, ch = im.size
        if cw / ch > target_ratio:
            new_w = int(ch * target_ratio)
            im = im.crop(((cw - new_w) // 2, 0, (cw + new_w) // 2, ch))
        else:
            new_h = int(cw / target_ratio)
            im = im.crop((0, 0, cw, min(ch, new_h)))
        im = im.resize((720, 540), Image.LANCZOS)
        dst = OUT / f"{pid}.jpg"
        im.save(dst, "JPEG", quality=78, optimize=True, progressive=True)
        print(f"{pid}: {dst.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
