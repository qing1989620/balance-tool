"""装配《项目原理文档》并输出 .docx。

三遍构建，解决两个一致性问题：

1. 公式交叉引用：第一遍收集 label → 编号，后续用映射解析正文里的 {{标签}}。
2. 目录页码：目录在正文之前，但页码要等整篇排版完才知道。
   因此先用占位页码排一版（行数与最终一致），转成 PDF 量出真实页码，再排终版。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import docxkit as K
import sec_back
import sec_data
import sec_decision
import sec_econ
import sec_front
import sec_model
import sec_sys

META = {
    "doc_no": "TCA-TECH-2026-001",
    "version": "v1.3",
    "author": "项目技术组",
    "date": "2026 年 12 月",
}

OUT = Path(__file__).resolve().parent.parent / "docs" / "项目原理文档.docx"
TMP_DOCX = Path(__file__).resolve().parent / "_pass1.docx"
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"


def _assemble(resolve: dict | None, frozen_log: list | None, toc_entries: list):
    K.reset_equations()
    K.HEADINGS.clear()
    K.PLANNED_TOC = toc_entries
    K.FROZEN["map"] = resolve
    K.FROZEN["log"] = frozen_log

    doc = K.new_document()
    K.add_header_footer(
        doc,
        "税无遗策 · 项目原理文档",
        f"{META['version']}　内部",
    )
    sec_front.build(doc, META)
    sec_data.build(doc)
    sec_model.build(doc)
    sec_econ.build(doc)
    sec_decision.build(doc)
    sec_sys.build(doc)
    sec_back.build(doc)
    return doc


def _measure(docx_path: Path, entries: list[tuple[int, str]]) -> dict[str, int]:
    """把 docx 转 PDF，量出每个标题所在的页码（从 1 开始）。"""
    subprocess.run(
        [SOFFICE, "--headless", "--convert-to", "pdf",
         "--outdir", str(docx_path.parent), str(docx_path)],
        check=True, capture_output=True, timeout=300,
    )
    pdf_path = docx_path.with_suffix(".pdf")

    import pymupdf

    pdf = pymupdf.open(pdf_path)
    norm = lambda s: re.sub(r"\s+", "", s)          # noqa: E731
    pages = [norm(p.get_text()) for p in pdf]

    keys = [norm(t) for _, t in entries]
    # 目录页特征：一页里出现 6 个以上标题
    toc_pages = {
        i for i, text in enumerate(pages)
        if sum(1 for k in keys if k and k in text) >= 6
    }

    result: dict[str, int] = {}
    cursor = 0
    for (_, title), key in zip(entries, keys):
        for i in range(cursor, len(pages)):
            if i in toc_pages:
                continue
            if key and key in pages[i]:
                result[title] = i + 1
                cursor = i
                break

    pdf.close()
    return result


def main():
    # ---- 第一遍：只为拿到标题清单与公式编号 ----
    _assemble(resolve=None, frozen_log=None, toc_entries=[])
    headings = list(K.HEADINGS)
    entries = [(lvl, txt) for lvl, txt in headings if lvl <= 2 and txt != "目录"]
    eq_map = dict(K.EQ_MAP)
    eq_log = [dict(e) for e in K.EQ_LOG]

    # ---- 第二遍：占位页码排版，供量页码 ----
    doc1 = _assemble(resolve=eq_map, frozen_log=eq_log, toc_entries=entries)
    doc1.save(TMP_DOCX)
    K.TOC_PAGES = _measure(TMP_DOCX, entries)
    missing = [t for _, t in entries if t not in K.TOC_PAGES]

    # ---- 第三遍：终版 ----
    doc2 = _assemble(resolve=eq_map, frozen_log=eq_log, toc_entries=entries)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc2.save(OUT)

    by_ch: dict[str, int] = {}
    for e in eq_log:
        by_ch[e["chapter"]] = by_ch.get(e["chapter"], 0) + 1

    print("公式总数：", len(eq_log), "分布：", by_ch)
    print("已打标签：", len(eq_map))
    print("目录条目：", len(entries), "已定位：", len(K.TOC_PAGES))
    if missing:
        print("!! 未定位到页码：", missing)
    print(f"输出：{OUT}  （{OUT.stat().st_size / 1024:.0f} KB）")

    for p in (TMP_DOCX, TMP_DOCX.with_suffix(".pdf")):
        if p.exists():
            p.unlink()


if __name__ == "__main__":
    main()
