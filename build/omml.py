"""LaTeX 子集 → OMML（Office Math Markup Language）。

为什么要自己写：本机没有 pandoc，Office 的 MML2OMML.XSL 也找不到，
但技术文档里的公式必须是 Word 原生可编辑对象，不能是图片。
因此实现一个够用的递归下降转换器，只覆盖文档里真实出现的语法。

约定两条，写公式时必须遵守：
1. 求和/连乘的求和体必须整体加花括号，如 \\sum_{i=1}^{n}\\left(a_i b_i\\right)
   因为解析器把「下一个原子」当作求和体，不加括号会截断。
2. \\log、\\max 等函数名后面可以直接跟 _{...} 下标。
"""

from __future__ import annotations

import re

from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ",
    "vartheta": "ϑ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ",
    "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "varsigma": "ς",
    "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ",
    "chi": "χ", "psi": "ψ", "omega": "ω", "ell": "ℓ",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
}

SYMBOL = {
    "cdot": "·", "times": "×", "div": "÷", "pm": "±",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠",
    "approx": "≈", "equiv": "≡", "sim": "∼", "propto": "∝",
    "in": "∈", "notin": "∉", "subset": "⊂", "supset": "⊃",
    "subseteq": "⊆", "supseteq": "⊇", "cup": "∪", "cap": "∩",
    "emptyset": "∅", "varnothing": "∅", "nothing": "∅", "forall": "∀", "exists": "∃",
    "to": "→", "rightarrow": "→", "Rightarrow": "⇒", "leftarrow": "←",
    "Longrightarrow": "⟹", "Longleftarrow": "⟸", "Leftrightarrow": "⟺",
    "longrightarrow": "⟶", "longmapsto": "⟼", "mapsto": "↦",
    "iff": "⟺", "implies": "⟹",
    "infty": "∞", "partial": "∂", "nabla": "∇", "ell": "ℓ",
    "ldots": "…", "cdots": "⋯", "dots": "…",
    "quad": "\u2003", "qquad": "\u2003\u2003",
    "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉",
    "langle": "⟨", "rangle": "⟩", "mid": "|", "vert": "|",
    "prime": "′", "circ": "∘", "star": "⋆", "ast": "∗",
    "therefore": "∴", "because": "∵", "oplus": "⊕", "otimes": "⊗",
    "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "lnot": "¬", "neg": "¬",
    "bigwedge": "∧", "bigvee": "∨", "bigcup": "∪", "bigcap": "∩",
    "%": "%", "{": "{", "}": "}", "_": "_", "#": "#", "&": "&",
    ",": "\u2009", ";": "\u2005", "!": "", " ": "\u2009",
    "|": "|", "Vert": "‖",
}

FUNCS = {
    "log", "ln", "exp", "max", "min", "arg", "sin", "cos", "tan",
    "lim", "sup", "inf", "det", "Pr", "sgn", "rank",
}

# 组合附加符（会叠在前一个字符上）
ACCENTS = {
    "tilde": "\u0303", "bar": "\u0305", "hat": "\u0302",
    "vec": "\u20d7", "dot": "\u0307", "ddot": "\u0308",
}

TOKEN = re.compile(
    r"\\[a-zA-Z]+"          # 命令
    r"|\\."                  # 转义单字符
    r"|[{}^_\[\]]"           # 结构符
    r"|\d+(?:\.\d+)?"        # 数字
    r"|[^\s{}^_\[\]\\]"      # 单字符
)


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


def _run(text: str, *, plain: bool = False, nor: bool = False) -> str:
    """生成一个数学 run。plain=直立，nor=正文体（非斜体、非数学字体）。"""
    if nor:
        pr = "<m:rPr><m:nor/></m:rPr>"
    elif plain:
        pr = '<m:rPr><m:sty m:val="p"/></m:rPr>'
    else:
        pr = ""
    return f'<m:r>{pr}<m:t xml:space="preserve">{_esc(text)}</m:t></m:r>'


class _Conv:
    def __init__(self, src: str) -> None:
        self.toks = TOKEN.findall(src)
        self.i = 0

    # -- 基础读写 --------------------------------------------------
    def peek(self) -> str | None:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self) -> str:
        tok = self.toks[self.i]
        self.i += 1
        return tok

    # -- 递归下降 --------------------------------------------------
    def parse_seq(self, stop: tuple[str, ...] = ()) -> str:
        parts: list[str] = []
        while True:
            tok = self.peek()
            if tok is None or tok == "}" or tok in stop:
                break
            parts.append(self.parse_item())
        return "".join(parts)

    def parse_seq_depth(self) -> str:
        """读取 \\left ... \\right 之间的内容。

        关键：判断「这是我的 \\right 还是内层的」不能靠预扫深度，
        因为内层 \\left 会被 parse_item 递归消费掉（连同它自己的 \\right）。
        因此这里只用「嵌套计数器」判断当前这层的收尾：
        遇到 \\left 时计数 +1（内层会自行配对并把计数减回来），
        遇到 \\right 时计数 -1，减到 0 就是外层这一了。
        """
        depth = 1
        parts: list[str] = []
        while True:
            tok = self.peek()
            if tok is None:
                break
            if tok == "\\right":
                depth -= 1
                if depth == 0:
                    break
            parts.append(self.parse_item())
        return "".join(parts)

    def parse_group(self) -> str:
        """读一个花括号组，或一个带上下标的原子。"""
        if self.peek() == "{":
            self.take()
            body = self.parse_seq(stop=("}",))
            if self.peek() == "}":
                self.take()
            return body
        return self.parse_item()

    def parse_raw_group(self) -> str:
        """读取花括号内的原始字符（不求值），用于 \\text{}。"""
        if self.peek() != "{":
            return self.take() if self.peek() else ""
        depth, buf = 0, []
        while True:
            tok = self.peek()
            if tok is None:
                break
            if tok == "{":
                depth += 1
                if depth == 1:
                    self.take()
                    continue
            elif tok == "}":
                depth -= 1
                if depth == 0:
                    self.take()
                    break
            tok = self.take()
            # 组内若还有嵌套命令，按语义求值（\mathrm{req} 才能得到 req 而不是 \mathrm），
            # 否则 `x_{i}` 这类会退化成字面花括号，再被 Word 渲染成乱码。
            if tok.startswith("\\") and tok[1:] in SYMBOL and tok[1:] not in GREEK:
                buf.append(SYMBOL[tok[1:]])
            elif tok.startswith("\\") and tok[1:] in GREEK:
                buf.append(GREEK[tok[1:]])
            else:
                buf.append(tok)
        return "".join(buf)

    def parse_rows(self) -> list[str]:
        """读取 cases/array 环境的多行，\\\\ 分行，& 分列。"""
        rows: list[str] = []
        while True:
            rows.append(self.parse_seq(stop=("\\\\", "\\end")))
            if self.peek() == "\\\\":
                self.take()
                continue
            if self.peek() == "\\end":
                self.take()
                self.parse_raw_group()
            break
        return rows

    def attach_scripts(self, base: str) -> str:
        sub = sup = None
        while self.peek() in ("_", "^"):
            kind = self.take()
            group = self.parse_group()
            if kind == "_":
                sub = group
            else:
                sup = group
        if sub is not None and sup is not None:
            return (
                f"<m:sSubSup><m:e>{base}</m:e><m:sub>{sub}</m:sub>"
                f"<m:sup>{sup}</m:sup></m:sSubSup>"
            )
        if sub is not None:
            return f"<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>"
        if sup is not None:
            return f"<m:sSup><m:e>{base}</m:e><m:sup>{sup}</m:sup></m:sSup>"
        return base

    def parse_item(self) -> str:
        tok = self.peek()
        if tok is None:
            return ""

        # 分段函数（cases 环境）
        if tok == "\\begin":
            self.take()
            env = self.parse_raw_group().strip()
            if env in ("cases", "array", "aligned"):
                rows = self.parse_rows()
                inner = "".join(f"<m:e>{row}</m:e>" for row in rows)
                eq_arr = f"<m:eqArr>{inner}</m:eqArr>"
                return (
                    '<m:d><m:dPr><m:begChr m:val="{"/><m:endChr m:val=""/>'
                    f"</m:dPr><m:e>{eq_arr}</m:e></m:d>"
                )
            return ""

        # 分式
        if tok in ("\\frac", "\\dfrac", "\\tfrac"):
            self.take()
            num = self.parse_group()
            den = self.parse_group()
            return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"

        # 根式
        if tok == "\\sqrt":
            self.take()
            deg = ""
            if self.peek() == "[":
                self.take()
                deg = self.parse_seq(stop=("]",))
                if self.peek() == "]":
                    self.take()
            body = self.parse_group()
            hide = "" if deg else '<m:degHide m:val="1"/>'
            return (
                f"<m:rad><m:radPr>{hide}</m:radPr><m:deg>{deg}</m:deg>"
                f"<m:e>{body}</m:e></m:rad>"
            )

        # 大型运算符
        if tok in ("\\sum", "\\prod", "\\int"):
            ch = {"\\sum": "∑", "\\prod": "∏", "\\int": "∫"}[tok]
            self.take()
            sub = sup = ""
            while self.peek() in ("_", "^"):
                kind = self.take()
                group = self.parse_group()
                if kind == "_":
                    sub = group
                else:
                    sup = group
            body = self.parse_group()
            sub_hide = "0" if sub else "1"
            sup_hide = "0" if sup else "1"
            return (
                "<m:nary><m:naryPr>"
                f'<m:chr m:val="{ch}"/><m:limLoc m:val="undOvr"/>'
                f'<m:subHide m:val="{sub_hide}"/><m:supHide m:val="{sup_hide}"/>'
                f"</m:naryPr><m:sub>{sub}</m:sub><m:sup>{sup}</m:sup>"
                f"<m:e>{body}</m:e></m:nary>"
            )

        # 定界符
        if tok == "\\left":
            self.take()
            beg = self.take() if self.peek() else "("
            body = self.parse_seq_depth()
            end = ")"
            if self.peek() == "\\right":
                self.take()
                end = self.take() if self.peek() else ")"
            if beg == ".":
                beg = ""
            if end == ".":
                end = ""
            beg = SYMBOL.get(beg.lstrip("\\"), beg.lstrip("\\"))
            end = SYMBOL.get(end.lstrip("\\"), end.lstrip("\\"))
            return self.attach_scripts(
                f'<m:d><m:dPr><m:begChr m:val="{_esc(beg)}"/>'
                f'<m:endChr m:val="{_esc(end)}"/></m:dPr>'
                f"<m:e>{body}</m:e></m:d>"
            )

        # 正文
        if tok in ("\\text", "\\mathrm", "\\operatorname"):
            self.take()
            return self.attach_scripts(_run(self.parse_raw_group(), nor=True))

        # 字体命令：花体/黑板体/无衬线，统一降为直立字母，保证不丢字符
        if tok in ("\\mathcal", "\\mathbb", "\\mathsf", "\\mathbf", "\\mathfrak"):
            self.take()
            raw = self.parse_raw_group().strip()
            if tok == "\\mathbb" and raw in ("1", "I"):
                raw = "𝟙"
            return self.attach_scripts(_run(raw, plain=True))

        # 附加符
        if tok.startswith("\\") and tok[1:] in ACCENTS:
            self.take()
            ch = ACCENTS[tok[1:]]
            body = self.parse_group()
            return self.attach_scripts(
                f'<m:acc><m:accPr><m:chr m:val="{ch}"/></m:accPr>'
                f"<m:e>{body}</m:e></m:acc>"
            )

        # 上划线
        if tok == "\\overline":
            self.take()
            body = self.parse_group()
            return self.attach_scripts(
                '<m:bar><m:barPr><m:pos m:val="top"/></m:barPr>'
                f"<m:e>{body}</m:e></m:bar>"
            )

        # 对齐占位符：转成两个全角空格，让分段函数的条件列大致对齐
        if tok == "&":
            self.take()
            return _run("\u2003\u2003", plain=True)

        # 函数名
        if tok.startswith("\\") and tok[1:] in FUNCS:
            self.take()
            return self.attach_scripts(_run(tok[1:], plain=True))

        # 希腊字母与符号
        if tok.startswith("\\"):
            self.take()
            name = tok[1:]
            if name in GREEK:
                letter = GREEK[name]
                return self.attach_scripts(_run(letter, plain=not name[0].islower()))
            if name in SYMBOL:
                return self.attach_scripts(_run(SYMBOL[name], plain=True))
            # 未知命令：原样输出字母名，避免静默丢失
            return self.attach_scripts(_run(name, plain=True))

        # 普通字符
        self.take()
        if tok.isdigit() or re.fullmatch(r"\d+\.\d+", tok):
            return self.attach_scripts(_run(tok, plain=True))
        if tok.isalpha():
            return self.attach_scripts(_run(tok))
        return self.attach_scripts(_run(tok, plain=True))


def omml_xml(latex: str) -> str:
    """把 LaTeX 子集转成 <m:oMath> 的 XML 字符串。"""
    body = _Conv(latex).parse_seq()
    return (
        f'<m:oMath {nsdecls("m", "w")}>{body}</m:oMath>'
    )


def omml_element(latex: str):
    """返回可直接 append 到 w:p 的 OMML 元素。"""
    return parse_xml(omml_xml(latex))


def latex_to_text(latex: str) -> str:
    """降级用：把 LaTeX 粗化为纯文本，便于日志与校验。"""
    s = latex
    s = re.sub(r"\\text\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\mathrm\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\([a-zA-Z]+)", lambda m: GREEK.get(m.group(1), SYMBOL.get(m.group(1), m.group(1))), s)
    s = s.replace("{", "").replace("}", "").replace("\\", "")
    return s
