"""第二轮补抓：对失败条目，从 OpenAlex 的全部 locations 里逐个尝试 PDF 镜像。"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "analysis" / "download_log.json"
OUT = ROOT / "pdf"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def openalex_urls(rec: dict) -> list[str]:
    urls = []
    ident = rec.get("doi") or rec.get("title") or ""
    if not ident:
        return urls
    q = urllib.parse.quote(ident.strip())
    if rec.get("doi"):
        url = "https://api.openalex.org/works/" + q
    else:
        url = "https://api.openalex.org/works?search=" + q + "&per-page=1"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
        work = data.get("results", [None])[0] if "results" in data else data
        for loc in (work or {}).get("locations", []) or []:
            for key in ("pdf_url", "landing_page_url"):
                u = loc.get(key)
                if u and u.lower().endswith(".pdf") and u not in urls:
                    urls.append(u)
    except Exception as exc:
        print("  OA 查询失败:", type(exc).__name__, str(exc)[:70])
    return urls


def extra_urls(rec: dict) -> list[str]:
    """针对已知站点的替代入口。"""
    title = (rec.get("title") or "").lower()
    urls = []
    if "arxiv" in title:
        m = re.search(r"(\d{4}\.\d{4,5})", rec.get("title", ""))
        if m:
            aid = m.group(1)
            urls += [f"https://export.arxiv.org/pdf/{aid}",
                     f"https://arxiv.org/pdf/{aid}v1",
                     f"https://arxiv.org/pdf/{aid}v2"]
    if "temporary vat cut" in title:
        urls += ["https://www.econstor.eu/bitstream/10419/328247/1/1937854949.pdf",
                 "https://www.ifo.de/DocDL/cesifo1_wp10937.pdf"]
    if "bunching estimator" in title:
        urls += ["https://www.cesifo.org/DocDL/cesifo1_wp6736.pdf",
                 "https://www.ifo.de/DocDL/cesifo1_wp6736.pdf"]
    if "rental housing market" in title:
        urls += ["https://www.doria.fi/bitstream/handle/10024/171342/wp122.pdf",
                 "https://www.aeaweb.org/conference/2026/program"]
    return urls


def try_download(url: str, path: Path) -> tuple[bool, int, str]:
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Accept": "application/pdf,*/*",
            "Referer": "https://www.google.com/",
        })
        with urllib.request.urlopen(req, timeout=22) as r:
            data = r.read()
        if data[:4] == b"%PDF" and len(data) > 5000:
            path.write_bytes(data)
            return True, len(data), ""
        return False, 0, f"非PDF {data[:12]!r}"
    except Exception as exc:
        return False, 0, f"{type(exc).__name__}: {str(exc)[:60]}"


def main():
    log = json.loads(LOG.read_text(encoding="utf-8"))
    failed = [r for r in log if not r.get("ok")]
    print("待补抓", len(failed), "篇", flush=True)

    for rec in failed:
        slug = re.sub(r"[^A-Za-z0-9]+", "_", (rec.get("title") or "paper")[:70]).strip("_")
        fname = rec.get("local") or (next((p.name for p in OUT.glob("*_" + slug + ".pdf")), None))
        if not fname:
            # 从原编号恢复
            idx = log.index(rec) + 1
            fname = f"{idx:02d}_{slug}.pdf"
        path = OUT / fname
        if path.exists() and path.stat().st_size > 5000:
            rec["ok"] = True
            rec["local"] = fname
            rec["bytes"] = path.stat().st_size
            rec["error"] = ""
            continue

        candidates = openalex_urls(rec) + extra_urls(rec)
        print("\n", rec["title"][:80], flush=True)
        done = False
        for url in candidates:
            ok, n, err = try_download(url, path)
            print(f"   {'OK' if ok else '--'} {n:>8} {url[:105]}", flush=True)
            if ok:
                rec.update(ok=True, local=fname, bytes=n, error="", pdf=url)
                done = True
                break
            time.sleep(0.15)
        if not done:
            print("   => 仍失败", flush=True)

    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n最终成功", sum(1 for r in log if r["ok"]), "/", len(log), flush=True)


if __name__ == "__main__":
    main()
