"""Word 文档装配工具箱（学术严谨型版式）。

约定：
- 正文 宋体 / Times New Roman 10.5pt，行距 1.5，首行缩进 2 字符
- 标题 黑体，一级 18pt / 二级 14pt / 三级 12pt / 四级 10.5pt
- 表格三线式，表题在上，表内 9pt
- 公式居中，编号右对齐，占用制表位
- 页眉左文档名右版本，页脚居中页码

文本支持三种行内标记：
    **加粗**    `等宽代码`    $行内公式$
"""

from __future__ import annotations

import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import (WD_ALIGN_PARAGRAPH, WD_LINE_SPACING,
                            WD_TAB_ALIGNMENT, WD_TAB_LEADER)
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

from omml import omml_element

# ---- 版式常量 ----
PAGE_W, PAGE_H = 21.0, 29.7          # A4
MARGIN_LR, MARGIN_TB = 2.6, 2.5      # cm
TEXT_W = PAGE_W - 2 * MARGIN_LR      # 15.8 cm

BODY_FONT_CN = "宋体"
BODY_FONT_EN = "Times New Roman"
HEAD_FONT = "黑体"
MONO_FONT = "Consolas"

INK = RGBColor(0x1A, 0x1A, 0x1A)
MUTED = RGBColor(0x59, 0x59, 0x59)
ACCENT = RGBColor(0x1F, 0x4E, 0x3D)   # 深墨绿，与产品主色一致

_INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\$[^$]+\$)")


# ---------------- 底层工具 ----------------

def _set_run_font(run, *, cn=BODY_FONT_CN, en=BODY_FONT_EN, size=None,
                  bold=None, color=None, italic=None):
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:cs"), en)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _first_line_indent(paragraph, chars: float = 2.0, size: float = 10.5):
    """按「字符」设置首行缩进，随字号自适应，比固定 cm 更稳。"""
    ppr = paragraph._p.get_or_add_pPr()
    ind = ppr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        ppr.append(ind)
    ind.set(qn("w:firstLine"), str(int(chars * size * 20)))
    ind.set(qn("w:firstLineChars"), str(int(chars * 100)))


def _shade(cell_or_par, hex_fill: str):
    pr = cell_or_par._element.get_or_add_tcPr() if hasattr(cell_or_par, "_element") and hasattr(cell_or_par._element, "get_or_add_tcPr") else None
    if pr is None:
        return
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pr.append(shd)


def _cell_border(cell, edge: str, sz: int, color: str = "000000"):
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    el = OxmlElement(f"w:{edge}")
    if sz <= 0:
        el.set(qn("w:val"), "nil")
    else:
        el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(max(sz, 0)))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), color)
    borders.append(el)


# ---------------- 文档骨架 ----------------

def new_document() -> Document:
    doc = Document()

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(PAGE_W), Cm(PAGE_H)
    sec.left_margin = sec.right_margin = Cm(MARGIN_LR)
    sec.top_margin = Cm(MARGIN_TB)
    sec.bottom_margin = Cm(MARGIN_TB)
    sec.header_distance = Cm(1.4)
    sec.footer_distance = Cm(1.5)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT_EN
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), BODY_FONT_EN)
    rfonts.set(qn("w:hAnsi"), BODY_FONT_EN)
    rfonts.set(qn("w:eastAsia"), BODY_FONT_CN)
    pf = normal.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)

    # 标题层级：字号、字体、间距
    spec = {
        1: (18, 18, 10),
        2: (14, 14, 8),
        3: (12, 10, 6),
        4: (10.5, 8, 4),
    }
    for level, (size, before, after) in spec.items():
        st = doc.styles[f"Heading {level}"]
        st.font.name = BODY_FONT_EN
        st.font.size = Pt(size)
        st.font.bold = level >= 3
        st.font.color.rgb = INK if level > 1 else ACCENT
        srpr = st.element.get_or_add_rPr()
        srf = srpr.find(qn("w:rFonts"))
        if srf is None:
            srf = OxmlElement("w:rFonts")
            srpr.insert(0, srf)
        srf.set(qn("w:ascii"), HEAD_FONT)
        srf.set(qn("w:hAnsi"), HEAD_FONT)
        srf.set(qn("w:eastAsia"), HEAD_FONT)
        spf = st.paragraph_format
        spf.space_before = Pt(before)
        spf.space_after = Pt(after)
        spf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
        spf.line_spacing = 1.25
        spf.keep_with_next = True

    for name, font, size in (("List Bullet", BODY_FONT_EN, 10.5),
                             ("List Number", BODY_FONT_EN, 10.5)):
        try:
            st = doc.styles[name]
            st.font.name = font
            st.font.size = Pt(size)
        except KeyError:
            pass

    return doc


def _enable_update_fields(doc: Document):
    """让 Word 打开时提示更新域，目录与页码自动填充。"""
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        settings.append(el)


def add_header_footer(doc: Document, left_text: str, right_text: str):
    sec = doc.sections[0]

    hp = sec.header.paragraphs[0]
    hp.text = ""
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
    r = hp.add_run(f"{left_text}\t{right_text}")
    _set_run_font(r, size=8.5, color=MUTED)
    _hairline(hp, edge="bottom")

    fp = sec.footer.paragraphs[0]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = fp.add_run("— ")
    _set_run_font(r1, size=9, color=MUTED)
    _add_field(fp, "PAGE")
    r2 = fp.add_run(" —")
    _set_run_font(r2, size=9, color=MUTED)


def _hairline(paragraph, edge="bottom", sz=6, color="BFBFBF"):
    ppr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    el = OxmlElement(f"w:{edge}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "2")
    el.set(qn("w:color"), color)
    borders.append(el)
    ppr.append(borders)


def _add_field(paragraph, field: str):
    r = paragraph.add_run()
    _set_run_font(r, size=9, color=MUTED)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field} "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r._r.append(fld_begin)
    r._r.append(instr)
    r._r.append(fld_end)


# ---------------- 行内富文本 ----------------

def add_rich(paragraph, text: str, *, size: float = 10.5, color=INK,
             cn=BODY_FONT_CN, en=BODY_FONT_EN, bold_all: bool = False):
    """解析 **加粗** / `代码` / $公式$ 三种行内标记，并展开 {{{公式别名}}} 交叉引用。"""
    text = _REF.sub(lambda m: fmt_ref(m.group(1)), text)
    for chunk in _INLINE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 4:
            r = paragraph.add_run(chunk[2:-2])
            _set_run_font(r, cn=cn, en=en, size=size, bold=True, color=color)
        elif chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 2:
            r = paragraph.add_run(chunk[1:-1])
            _set_run_font(r, cn=MONO_FONT, en=MONO_FONT, size=size - 1.0, color=color)
        elif chunk.startswith("$") and chunk.endswith("$") and len(chunk) > 2:
            paragraph._p.append(omml_element(chunk[1:-1]))
        else:
            r = paragraph.add_run(chunk)
            _set_run_font(r, cn=cn, en=en, size=size, bold=bold_all, color=color)
    return paragraph


# ---------------- 块级元素 ----------------

def h(doc: Document, level: int, text: str, *, page_break: bool = False):
    if page_break:
        doc.add_page_break()
    para = doc.add_heading(level=level)
    HEADINGS.append((level, text))
    add_rich(para, text, size={1: 18, 2: 14, 3: 12, 4: 10.5}[level],
             cn=HEAD_FONT, en=HEAD_FONT, bold_all=(level >= 3))
    for r in para.runs:
        r.font.color.rgb = INK if level > 1 else ACCENT
    return para


def p(doc: Document, text: str, *, indent: bool = True, size: float = 10.5,
      align=None, space_after: float = 4, color=INK, bold=False):
    para = doc.add_paragraph()
    if indent:
        _first_line_indent(para, 2.0, size)
    if align is not None:
        para.alignment = align
    para.paragraph_format.space_after = Pt(space_after)
    add_rich(para, text, size=size, color=color, bold_all=bold)
    return para


def bullets(doc: Document, items: list[str], *, style: str = "List Bullet",
            size: float = 10.5):
    out = []
    for item in items:
        para = doc.add_paragraph(style=style)
        para.paragraph_format.space_after = Pt(2)
        para.paragraph_format.left_indent = Cm(0.9)
        para.paragraph_format.line_spacing = 1.4
        add_rich(para, item, size=size)
        out.append(para)
    return out


def numbered(doc: Document, items: list[str], *, size: float = 10.5):
    """有序列表。

    不用 Word 的 List Number 样式：它会在全文范围内续号，
    上一章末尾排到 12，下一章的第一条就变成 13。这里显式写序号，
    每条独立，跨章节也不会串。
    """
    out = []
    for i, item in enumerate(items, 1):
        para = doc.add_paragraph()
        pf = para.paragraph_format
        pf.space_after = Pt(2)
        pf.left_indent = Cm(1.0)
        pf.first_line_indent = Cm(-1.0)
        pf.line_spacing = 1.4
        pf.tab_stops.add_tab_stop(Cm(1.0))
        add_rich(para, f"{i}.\t{item}", size=size)
        out.append(para)
    return out


def caption(doc: Document, text: str, *, above: bool = False):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(6 if above else 3)
    para.paragraph_format.space_after = Pt(3 if above else 8)
    add_rich(para, text, size=9.5, color=MUTED, cn=HEAD_FONT, en=HEAD_FONT)
    return para


_EQ = {"prefix": "", "n": 0}
_TBL = {"prefix": "", "n": 0}

# 公式登记表：用于自动生成公式索引与解析正文里的交叉引用
HEADINGS: list[tuple[int, str]] = []
PLANNED_TOC: list[tuple[int, str]] = []
TOC_PAGES: dict[str, int] = {}

EQ_MAP: dict[str, str] = {}
EQ_LOG: list[dict] = []
FROZEN: dict = {"log": None, "map": None}

_REF = re.compile(r"\{\{([A-Za-z0-9_.\-]+)\}\}")


def reset_equations():
    EQ_MAP.clear()
    EQ_LOG.clear()


def fmt_ref(key: str) -> str:
    src = FROZEN["map"] if FROZEN["map"] is not None else EQ_MAP
    num = src.get(key)
    return f"（{num}）" if num else "（?）"


def start_chapter(prefix: str):
    """切换章节，重置公式与表格编号（形如 (5-1)、表 5-1）。"""
    _EQ["prefix"] = prefix
    _EQ["n"] = 0
    _TBL["prefix"] = prefix
    _TBL["n"] = 0


def table(doc: Document, header: list[str], rows: list[list[str]], *,
          widths: list[float] | None = None, size: float = 9.0,
          caption_text: str | None = None, align_right: set[int] | None = None,
          header_fill: str = "F2F5F3", pad: float = 2.5):
    """三线表：顶线 1.5pt、表头下细线 0.75pt、底线 1.5pt。"""
    if caption_text:
        _TBL["n"] += 1
        prefix = f"{_TBL['prefix']}-" if _TBL["prefix"] else ""
        caption(doc, f"表 {prefix}{_TBL['n']}　{caption_text}", above=True)

    n_cols = len(header)
    tbl = doc.add_table(rows=1, cols=n_cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False

    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl._tbl.tblPr.append(layout)

    if widths is None:
        widths = [TEXT_W / n_cols] * n_cols
    scale = TEXT_W / sum(widths) if sum(widths) else 1.0
    widths = [w * scale for w in widths]

    # 固定列宽必须同时写 tblGrid 与 tcW，否则部分渲染器会按等分重排
    tbl_w = int(sum(widths) * 567)
    tbl_pr = tbl._tbl.tblPr
    tblw = OxmlElement("w:tblW")
    tblw.set(qn("w:w"), str(tbl_w))
    tblw.set(qn("w:type"), "dxa")
    tbl_pr.append(tblw)
    grid = tbl._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(int(w * 567)))

    align_right = align_right or set()

    def fill_row(cells, values, is_header: bool):
        for idx, (cell, value) in enumerate(zip(cells, values)):
            cell.width = Cm(widths[idx])
            para = cell.paragraphs[0]
            para.paragraph_format.space_before = Pt(pad)
            para.paragraph_format.space_after = Pt(pad)
            para.paragraph_format.line_spacing = 1.15
            if idx in align_right and not is_header:
                para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            add_rich(para, str(value), size=size,
                     cn=HEAD_FONT if is_header else BODY_FONT_CN,
                     en=HEAD_FONT if is_header else BODY_FONT_EN,
                     bold_all=is_header)

    fill_row(tbl.rows[0].cells, header, True)
    for cell in tbl.rows[0].cells:
        _cell_border(cell, "top", 12)
        _cell_border(cell, "bottom", 6)
        _shade(cell, header_fill)
    # 跨页时重复表头
    head_trpr = tbl.rows[0]._tr.get_or_add_trPr()
    head_trpr.append(OxmlElement("w:tblHeader"))

    for values in rows:
        row = tbl.add_row()
        if len(values) == 1:
            # 单元素行 = 分组标题行，跨列合并并加底色
            merged = row.cells[0].merge(row.cells[-1])
            for extra in merged.paragraphs[1:]:
                extra._element.getparent().remove(extra._element)
            para = merged.paragraphs[0]
            para.paragraph_format.space_before = Pt(6)
            para.paragraph_format.space_after = Pt(3)
            para.paragraph_format.line_spacing = 1.15
            add_rich(para, str(values[0]), size=size + 0.5,
                     cn=HEAD_FONT, en=HEAD_FONT, bold_all=True)
            _shade(merged, "E9EFEA")
            _cell_border(merged, "bottom", 0)
            continue
        fill_row(row.cells, values, False)
        for cell in row.cells:
            _cell_border(cell, "bottom", 0)   # 三线表不画内部横线

    # 底线
    for cell in tbl.rows[-1].cells:
        _cell_border(cell, "bottom", 12)

    # 表格整体禁止跨页断行
    for row in tbl.rows:
        trpr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trpr.append(cant)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 1.0
    spacer.add_run("").font.size = Pt(6)
    return tbl


def code(doc: Document, text: str, *, caption_text: str | None = None,
         size: float = 8.5):
    if caption_text:
        caption(doc, caption_text, above=True)
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(TEXT_W)
    _shade(cell, "F7F8F6")
    for edge in ("top", "bottom", "left", "right"):
        _cell_border(cell, edge, 4, "DCDFDA")
    para = cell.paragraphs[0]
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.line_spacing = 1.1
    lines = text.strip("\n").split("\n")
    for i, line in enumerate(lines):
        r = para.add_run(line)
        _set_run_font(r, cn=MONO_FONT, en=MONO_FONT, size=size, color=RGBColor(0x22, 0x33, 0x2C))
        if i < len(lines) - 1:
            r.add_break()
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.add_run("").font.size = Pt(6)
    return tbl


def note(doc: Document, label: str, text: str):
    """带左侧竖线的提示块，用于「注意」「诚实标注」这类旁注。"""
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(TEXT_W)
    _shade(cell, "F6F8F5")
    _cell_border(cell, "left", 18, "1F4E3D")
    for edge in ("top", "bottom", "right"):
        _cell_border(cell, edge, 2, "E2E8E0")
    para = cell.paragraphs[0]
    para.paragraph_format.space_before = Pt(3)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.line_spacing = 1.35
    r = para.add_run(f"{label}　")
    _set_run_font(r, cn=HEAD_FONT, en=HEAD_FONT, size=9.5, bold=True, color=ACCENT)
    add_rich(para, text, size=9.5)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.add_run("").font.size = Pt(6)
    return tbl


_EQUATION_COUNTER = {"n": 0}


def eq(doc: Document, latex: str, *, number: str | None = None,
       label: str | None = None, size: float = 11):
    """居中公式 + 右对齐编号，用制表位实现，便于 Word 里继续编辑。

    label 用于让正文以 {{{label}}} 的形式引用编号，避免手写编号与自动编号脱节。
    """
    if number is None:
        _EQ["n"] += 1
        prefix = f"{_EQ['prefix']}-" if _EQ["prefix"] else ""
        number = f"({prefix}{_EQ['n']})"

    bare = number.strip("()")
    if label:
        EQ_MAP[label] = bare
    EQ_LOG.append({"number": bare, "chapter": _EQ["prefix"], "label": label or ""})

    para = doc.add_paragraph()
    pf = para.paragraph_format
    pf.space_before = Pt(6)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.0
    pf.tab_stops.add_tab_stop(Cm(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
    pf.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)

    lead = para.add_run("\t")
    _set_run_font(lead, size=size)
    para._p.append(omml_element(latex))
    tail = para.add_run(f"\t{number}")
    _set_run_font(tail, size=10, color=INK)
    return para


def eq_reset():
    _EQUATION_COUNTER["n"] = 0


def toc_static(doc: Document, entries: list[tuple[int, str]], pages: dict[str, int]):
    """生成静态目录：右对齐制表位 + 点线引导，页码来自实测 PDF。"""
    for level, title in entries:
        para = doc.add_paragraph()
        pf = para.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.1
        if level == 1:
            pf.left_indent = Cm(0)
            pf.space_before = Pt(5)
        else:
            pf.left_indent = Cm(0.9)
        pf.tab_stops.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        body = title if level == 1 else title.split("　", 1)[-1]
        r = para.add_run(body)
        _set_run_font(r, cn=HEAD_FONT if level == 1 else BODY_FONT_CN,
                      en=HEAD_FONT if level == 1 else BODY_FONT_EN,
                      size=10.5 if level == 1 else 10,
                      bold=(level == 1), color=INK if level == 1 else MUTED)
        num = pages.get(title)
        r2 = para.add_run("\t" + (str(num) if num else "–"))
        _set_run_font(r2, size=10, color=MUTED)


def toc_field(doc: Document, levels: str = "1-3"):
    """插入目录域。Word 打开时会提示更新，随即生成真实目录。"""
    para = doc.add_paragraph()
    para.paragraph_format.space_after = Pt(6)
    r = para.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f' TOC \\o "{levels}" \\h \\z \\u '
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    hint = OxmlElement("w:t")
    hint.text = "右键此处选择「更新域」生成目录"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, hint, end):
        r._r.append(el)
    _set_run_font(r, size=10, color=MUTED)
    return para


def page_break(doc: Document):
    doc.add_page_break()
