"""第三批：2026 年 NBER / CESifo / MPRA / IFS 定向补抓。"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG_PATH = ROOT / "analysis" / "download_log.json"
LOG = json.loads(LOG_PATH.read_text(encoding="utf-8"))
OUT = ROOT / "pdf"

ITEMS = [
 ("NBER w35741 Optimal Taxation with Rational Inattention",
  "https://www.nber.org/system/files/working_papers/w35741/w35741.pdf",
  "NBER WP 35741", "https://www.nber.org/papers/w35741"),
 ("NBER w35747 Automation and Optimal Taxation",
  "https://www.nber.org/system/files/working_papers/w35747/w35747.pdf",
  "NBER WP 35747", "https://www.nber.org/papers/w35747"),
 ("NBER w35899 Net Present Value of the California Billionaire Tax Act",
  "https://www.nber.org/system/files/working_papers/w35899/w35899.pdf",
  "NBER WP 35899", "https://www.nber.org/papers/w35899"),
 ("NBER w35461 Should We Tax Trade A Pigouvian Perspective",
  "https://www.nber.org/system/files/working_papers/w35461/w35461.pdf",
  "NBER WP 35461", "https://www.nber.org/papers/w35461"),
 ("NBER w35698 Is a Dollar a Dollar Transfer Design",
  "https://www.nber.org/system/files/working_papers/w35698/w35698.pdf",
  "NBER WP 35698", "https://www.nber.org/papers/w35698"),
 ("NBER w35786 Macroeconomic Effect of Stimulus Checks",
  "https://www.nber.org/system/files/working_papers/w35786/w35786.pdf",
  "NBER WP 35786", "https://www.nber.org/papers/w35786"),
 ("CESifo 12747 Global Financial Transparency and Tax Compliance",
  "https://www.cesifo.org/DocDL/cesifo1_wp12747.pdf",
  "CESifo WP 12747", "https://www.cesifo.org/en/publikationen/2026/working-paper/global-financial-transparency-and-tax-compliance"),
 ("CESifo 12643 Estimating Tax-Dependent Compliance",
  "https://www.cesifo.org/DocDL/cesifo1_wp12643.pdf",
  "CESifo WP 12643", "https://www.cesifo.org/en/publikationen/2026/working-paper/estimating-tax-dependent-compliance"),
 ("MPRA 131443 Cumulative Difference Adjustment Tax",
  "https://mpra.ub.uni-muenchen.de/131443/1/MPRA_paper_131443.pdf",
  "MPRA 131443", "https://mpra.ub.uni-muenchen.de/id/eprint/131443"),
 ("MDPI 2227-7099 VAT Credit Refunds and Advanced Manufacturing",
  "https://www.mdpi.com/2227-7099/14/11/565/pdf", "MDPI 2026",
  "https://www.mdpi.com/2227-7099/14/11/565"),
 ("MDPI 2227-7099 Tax Incentives Innovation and Export",
  "https://www.mdpi.com/2227-7099/14/6/233/pdf", "MDPI 2026",
  "https://www.mdpi.com/2227-7099/14/6/233"),
 ("MDPI Sustainability VAT Credit Refund Green Innovation",
  "https://www.mdpi.com/2071-1050/18/16/8409/pdf", "Sustainability 2026",
  "https://www.mdpi.com/2071-1050/18/16/8409"),
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

start = len(LOG) + 1
for j, (title, url, venue, landing) in enumerate(ITEMS, start):
    slug = re.sub(r"[^A-Za-z0-9]+", "_", title[:70]).strip("_")
    fname = f"{j:02d}_{slug}.pdf"
    path = OUT / fname
    rec = {"title": title, "authors": [], "venue": venue, "doi": "", "year": 2026,
           "pdf": url, "landing": landing, "source": "Manual-batch3", "cited": None,
           "local": fname}
    if path.exists() and path.stat().st_size > 5000:
        rec.update(ok=True, bytes=path.stat().st_size, error="")
        LOG.append(rec)
        print(f"{j:>3}. SKIP {rec['bytes']:>9} {title[:66]}", flush=True)
        continue
    ok, n, err = False, 0, ""
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/pdf,*/*", "Referer": landing,
        })
        with urllib.request.urlopen(req, timeout=25) as r:
            data = r.read()
        if data[:4] == b"%PDF":
            path.write_bytes(data); ok, n = True, len(data)
        else:
            err = f"非PDF {data[:12]!r}"
    except Exception as exc:
        err = f"{type(exc).__name__}: {str(exc)[:70]}"
    rec.update(ok=ok, bytes=n, error="" if ok else err)
    if not ok:
        rec["local"] = None
    LOG.append(rec)
    print(f"{j:>3}. {'OK  ' if ok else 'FAIL'} {n:>9} {title[:66]}", flush=True)
    if not ok:
        print("      ", err[:110], flush=True)
    time.sleep(0.2)

LOG_PATH.write_text(json.dumps(LOG, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n累计成功", sum(1 for r in LOG if r["ok"]), "/", len(LOG), flush=True)
