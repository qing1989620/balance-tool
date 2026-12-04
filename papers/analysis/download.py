"""可续跑的论文下载器：已存在的 PDF 直接跳过，单请求超时 25 秒。"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "pdf"
OUT.mkdir(parents=True, exist_ok=True)

sel = json.loads((ROOT / "analysis" / "selected.json").read_text(encoding="utf-8"))

MANUAL = [
    ("NBER w34945 The elasticity of corporate taxable income across countries",
     "https://www.nber.org/system/files/working_papers/w34945/w34945.pdf",
     "NBER Working Paper 34945", "https://www.nber.org/papers/w34945"),
    ("NBER w35208 Estimating the Present Value of R&D Tax Benefits in the United States",
     "https://www.nber.org/system/files/working_papers/w35208/w35208.pdf",
     "NBER Working Paper 35208", "https://www.nber.org/papers/w35208"),
    ("NBER w35632 Taxpayer Behavior in the Age of AI",
     "https://www.nber.org/system/files/working_papers/w35632/w35632.pdf",
     "NBER Working Paper 35632", "https://www.nber.org/papers/w35632"),
    ("NBER w36002 Knowledge Without Taxation",
     "https://www.nber.org/system/files/working_papers/w36002/w36002.pdf",
     "NBER Working Paper 36002", "https://www.nber.org/papers/w36002"),
    ("arXiv 2508.21051 Language Models and Logic Programs for Trustworthy Tax Reasoning",
     "https://arxiv.org/pdf/2508.21051", "arXiv:2508.21051 / AAAI 2026",
     "https://arxiv.org/abs/2508.21051"),
    ("arXiv 2606.12777 Dynamic Programming without Contractivity",
     "https://arxiv.org/pdf/2606.12777", "arXiv:2606.12777",
     "https://arxiv.org/abs/2606.12777"),
    ("MDPI 2227-7099 VAT Credit Refunds and Advanced Manufacturing",
     "https://www.mdpi.com/2227-7099/14/11/565/pdf", "MDPI 2026",
     "https://www.mdpi.com/2227-7099/14/11/565"),
    ("MDPI Sustainability VAT Credit Refund and Green Innovation",
     "https://www.mdpi.com/2071-1050/18/16/8409/pdf", "Sustainability 2026",
     "https://www.mdpi.com/2071-1050/18/16/8409"),
    ("Springer Economics of Governance endogenous enforcement cycles",
     "https://link.springer.com/content/pdf/10.1007/s10101-026-00396-w.pdf",
     "Economics of Governance 2026",
     "https://link.springer.com/article/10.1007/s10101-026-00396-w"),
    ("INFORMS Polynomial-Time Algorithm for Optimal Stopping",
     "https://informs-stag.literatumonline.com/doi/pdf/10.1287/stsy.2024.0075",
     "Stochastic Systems 2026", "https://doi.org/10.1287/stsy.2024.0075"),
    ("SSRN Taxing Complexity",
     "https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID6257838_code.pdf?abstractid=6257838",
     "SSRN 2026", "https://ssrn.com/abstract=6257838"),
    ("SSRN Endogenizing Tax Complexity",
     "https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID6523558_code.pdf?abstractid=6523558",
     "SSRN 2026", "https://ssrn.com/abstract=6523558"),
]

items = []
for p in sel:
    items.append({
        "title": p["title"], "authors": p["authors"], "venue": p["venue"],
        "doi": p["doi"], "year": p["year"], "pdf": p["pdf"],
        "landing": p.get("landing"), "source": "OpenAlex", "cited": p.get("cited"),
    })
for title, url, venue, landing in MANUAL:
    items.append({"title": title, "authors": [], "venue": venue, "doi": "",
                  "year": 2026, "pdf": url, "landing": landing,
                  "source": "Manual", "cited": None})

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

log_path = ROOT / "analysis" / "download_log.json"
log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []

for idx, it in enumerate(items, 1):
    slug = re.sub(r"[^A-Za-z0-9]+", "_", (it["title"] or "paper")[:70]).strip("_")
    fname = f"{idx:02d}_{slug}.pdf"
    path = OUT / fname
    it["local"] = fname

    if path.exists() and path.stat().st_size > 5000:
        it["ok"] = True
        it["bytes"] = path.stat().st_size
        it["error"] = ""
        print(f"{idx:>3}. SKIP {it['bytes']:>9}  {(it['title'] or '')[:70]}", flush=True)
        continue

    ok, err, nbytes = False, "", 0
    try:
        req = urllib.request.Request(it["pdf"], headers={
            "User-Agent": UA,
            "Accept": "application/pdf,*/*",
            "Referer": it.get("landing") or "https://www.google.com/",
        })
        with urllib.request.urlopen(req, timeout=25) as r:
            data = r.read()
        if data[:4] == b"%PDF":
            path.write_bytes(data)
            ok, nbytes = True, len(data)
        else:
            err = f"非PDF，前16字节={data[:16]!r}"
    except Exception as exc:
        err = f"{type(exc).__name__}: {str(exc)[:90]}"

    it["ok"] = ok
    it["bytes"] = nbytes
    it["error"] = "" if ok else err
    if not ok:
        it["local"] = None
    print(f"{idx:>3}. {'OK  ' if ok else 'FAIL'} {nbytes:>9}  {(it['title'] or '')[:70]}", flush=True)
    if not ok:
        print("      ", err[:120], flush=True)
    time.sleep(0.2)

json.dump(items, log_path.open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\n成功:", sum(1 for x in items if x["ok"]), "/", len(items), flush=True)
