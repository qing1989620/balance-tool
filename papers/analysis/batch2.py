"""第二批：从 title_candidates 中按序号补抓高相关 2026 文献。"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAND = json.loads((ROOT / "analysis" / "title_candidates.json").read_text(encoding="utf-8"))
LOG_PATH = ROOT / "analysis" / "download_log.json"
LOG = json.loads(LOG_PATH.read_text(encoding="utf-8"))
OUT = ROOT / "pdf"

# 序号从 1 开始，对应 title_candidates.json 的打印序号
IDX = [1, 11, 12, 17, 25, 47, 58, 60, 63, 68, 75, 77, 87, 93, 115, 117, 126, 131, 137, 148, 100, 116, 146]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

start = len(LOG) + 1
for j, idx in enumerate(IDX, start):
    p = CAND[idx - 1]
    rec = {
        "title": p["title"], "authors": p["authors"], "venue": p["venue"],
        "doi": p["doi"], "year": p["year"], "pdf": p["pdf"],
        "landing": p.get("landing"), "source": "OpenAlex-batch2",
        "cited": p.get("cited"),
    }
    slug = re.sub(r"[^A-Za-z0-9]+", "_", (p["title"] or "paper")[:70]).strip("_")
    fname = f"{j:02d}_{slug}.pdf"
    path = OUT / fname
    rec["local"] = fname

    if path.exists() and path.stat().st_size > 5000:
        rec.update(ok=True, bytes=path.stat().st_size, error="")
        LOG.append(rec)
        print(f"{j:>3}. SKIP {rec['bytes']:>9} {p['title'][:66]}", flush=True)
        continue

    ok, n, err = False, 0, ""
    try:
        req = urllib.request.Request(p["pdf"], headers={
            "User-Agent": UA, "Accept": "application/pdf,*/*",
            "Referer": p.get("landing") or "https://www.google.com/",
        })
        with urllib.request.urlopen(req, timeout=25) as r:
            data = r.read()
        if data[:4] == b"%PDF":
            path.write_bytes(data)
            ok, n = True, len(data)
        else:
            err = f"非PDF {data[:12]!r}"
    except Exception as exc:
        err = f"{type(exc).__name__}: {str(exc)[:70]}"
    rec.update(ok=ok, bytes=n, error="" if ok else err)
    if not ok:
        rec["local"] = None
    LOG.append(rec)
    print(f"{j:>3}. {'OK  ' if ok else 'FAIL'} {n:>9} {p['title'][:66]}", flush=True)
    if not ok:
        print("      ", err[:110], flush=True)
    time.sleep(0.2)

LOG_PATH.write_text(json.dumps(LOG, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n累计成功", sum(1 for r in LOG if r["ok"]), "/", len(LOG), flush=True)
