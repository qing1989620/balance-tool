"""Text extraction for explicit references and local, read-only PDF previews."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

from app.core import studio

MAX_PDF = 32 * 1024**2
MAX_TEXT = 4 * 1024**2


def pdf(name):
    return name.lower().endswith(".pdf")


def extract(path, name):
    if not path.is_file():
        raise HTTPException(404, "原文件已不可用，请重新上传")
    if not pdf(name):
        try:
            return path.read_text(encoding="utf-8-sig")
        except UnicodeError:
            raise HTTPException(415, "文件不是可读取的 UTF-8 文本") from None
    if path.stat().st_size > MAX_PDF:
        raise HTTPException(413, "请按章节拆分 PDF 后引用，单份最多 32 MB")
    with path.open("rb") as source:
        if b"%PDF-" not in source.read(1024):
            raise HTTPException(415, "文件不是有效的 PDF")
    # The production service deliberately exposes only the Python venv in PATH.
    executable = "/usr/bin/pdftotext" if Path("/usr/bin/pdftotext").is_file() else shutil.which("pdftotext")
    if not executable:
        raise HTTPException(503, "当前主机缺少 PDF 读取组件，请联系管理员安装 Poppler")
    cmd = [executable, "-enc", "UTF-8", str(path.resolve()), "-"]
    if os.name == "posix" and Path("/usr/bin/prlimit").exists():
        cmd = ["/usr/bin/prlimit", "--as=536870912", "--cpu=10", "--fsize=5242880", "--", *cmd]
    try:
        with tempfile.TemporaryFile() as out:
            status = subprocess.run(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdout=out,
                                    env={"PATH": os.defpath, "LANG": "C.UTF-8"} if os.name == "posix" else None,
                                    timeout=14, check=False)
            out.seek(0)
            data = out.read(MAX_TEXT+1)
    except (subprocess.TimeoutExpired, OSError):
        raise HTTPException(422, "PDF 读取超时或失败，请先拆分文件") from None
    if len(data) > MAX_TEXT:
        raise HTTPException(413, "PDF 提取结果过大，请按章节拆分后再引用")
    if status.returncode:
        raise HTTPException(422, "PDF 无法解析，请检查文件是否加密或损坏")
    pages = data.decode("utf-8", errors="replace").split("\f")
    text = "\n\n".join(f"【第 {i} 页】\n{page.strip()}" for i, page in enumerate(pages, 1) if page.strip())
    if not text:
        raise HTTPException(422, "此 PDF 没有可提取的文字层，请先做 OCR 或上传文字版")
    return text


def lookup(query):
    """Only the user-visible query goes to search. Never append file or chat content."""
    try:
        response = httpx.post("https://api.deepseek.com/v1/tools/search",
                              json={"query": query, "count": 5, "need_content": False},
                              headers={"Authorization": "Bearer " + studio.key()},
                              timeout=9, trust_env=False, follow_redirects=False)
        response.raise_for_status()
        results = response.json()["results"]
        if not isinstance(results, list):
            raise ValueError
        items = []
        for r in results[:5]:
            url = str(r.get("url") or "")
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
                continue
            items.append({"title": str(r.get("title") or parts.hostname)[:160], "url": url,
                          "snippet": str(r.get("summary") or r.get("snippet") or "")[:550]})
        return items, True
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return [], False
