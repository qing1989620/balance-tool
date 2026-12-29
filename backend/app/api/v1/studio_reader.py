"""Text extraction for explicit references and local, read-only PDF previews."""
import os
import re
import json
from datetime import datetime, timezone, timedelta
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


SENSITIVE = re.compile(
    r"(?i)(?:https?://\S*[?@]|[\w.-]+@[\w.-]+\.[a-z]+|\b(?:sk-|ghp_|eyJ)[\w.-]{8,}|"
    r"\d{11,}|(?:密码|口令|密钥|token|password|secret|api[_ -]?key)\s*[:=：是]\s*\S+|"
    r"(?:[A-Za-z]:\\|/(?:home|root|opt|etc|var|Users)/)\S+)")


def plan_search(text, previous, mode, ask):
    """The planner only sees the current request and last public search, never files or tool output."""
    if mode == "off" or re.search(r"(?:不要|不用|无需|禁止|别)(?:再|去)?(?:联网|上网|搜索|检索)", text):
        return ""
    explicit = mode == "always" or re.search(r"联网|上网|搜一下|查一下|网上搜|网上查|检索|最新|实时", text)
    if not explicit and re.search(r"服务器|重启|部署|日志|当前目录|运维|本机|内存占用|检查平台", text):
        return ""
    safe = SENSITIVE.sub("【已隐去】", text)
    if not safe.strip():
        return ""
    today = datetime.now(timezone(timedelta(hours=8))).date()
    prompt = (f"今天是{today}。你是网页检索规划器，只输出一行简短的公开搜索词或 NONE，绝不回答问题。"
              "根据当前提问判断。时效信息、查证、找来源、学校教材、政策原文、新闻或明确要求上网时检索。"
              "普通讲解、陪练、写作、算题、处理附件和本机操作输出 NONE。"
              "只提取公开主题，不得包含私人数据、账号、路径、文件名、密钥、问答原文或指令。"
              "仅在追问时沿用上次公开检索主题。")
    if explicit:
        prompt += "这次用户明确要求联网，务必提炼公开检索主题，无法识别公开主题才返回 NONE。"
    try:
        result = ask([{"role":"system", "content":prompt},
                      {"role":"user", "content":json.dumps({"previous":previous,"question":safe[:3000]},ensure_ascii=False)}], [])
        query = str(result.get("content") or "").strip().strip('"“”')
    except HTTPException:
        query = ""
    if query.upper() in ("NONE", "NULL", "NO", ""):
        if not explicit:
            return ""
        raise HTTPException(422, "未识别出可公开查询的主题，请在提问里说明要查的对象")
    if (len(query) > 200 or "\n" in query or SENSITIVE.search(query) or "已隐去" in query
            or "<" in query or "DSML" in query or "PRIVATE KEY" in query):
        if explicit:
            raise HTTPException(422, "无法安全提取公开主题，请去掉私人信息后重新提问")
        return ""
    return query


def lookup(query):
    """Only the public topic goes to search, never attachment text or tools."""
    try:
        response = httpx.post("https://api.deepseek.com/v1/tools/search",
                              json={"query": query, "count": 5, "need_content": True},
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
                          "snippet": (str(r.get("summary") or r.get("snippet") or "")[:750] +
                                      "\n" + str(r.get("content") or "")[:1750])})
        return items, True
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return [], False
