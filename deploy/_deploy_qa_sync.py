# -*- coding: utf-8 -*-
"""上传后端改动 + 前端 dist，并重启服务。

服务器上 git 拉不动时用这个绕过去：直接覆盖文件，然后重启。
用法：DEPLOY_PASS=xxx python _deploy_qa_sync.py
"""
from __future__ import annotations

import os
import posixpath
import sys

import paramiko

HOST = "47.95.158.86"
USER = "root"
ROOT = "/opt/tax-credit-agent"
FILES = [
    "backend/app/models/qa.py",
    "backend/app/core/db.py",
    "backend/app/api/v1/qa.py",
]
DIST = r"D:/qing_zhuomian_/草稿区/1/tax-credit-agent/frontend/dist"
REMOTE_WWW = "/var/www/tax-credit"


def run(ssh, cmd: str) -> str:
    _, out, err = ssh.exec_command(cmd, timeout=180)
    code = out.channel.recv_exit_status()
    text = out.read().decode("utf-8", "ignore").strip()
    e = err.read().decode("utf-8", "ignore").strip()
    print(f"$ {cmd}\n  -> exit={code}" + (f"\n  {text}" if text else "") + (f"\n  [err] {e}" if e else ""))
    if code != 0:
        raise SystemExit(f"命令失败：{cmd}")
    return text


def upload_dir(sftp, local: str, remote: str) -> int:
    n = 0
    try:
        sftp.stat(remote)
    except IOError:
        sftp.mkdir(remote)
    for name in os.listdir(local):
        lp = os.path.join(local, name)
        rp = posixpath.join(remote, name)
        if os.path.isdir(lp):
            n += upload_dir(sftp, lp, rp)
        else:
            sftp.put(lp, rp)
            n += 1
    return n


def main() -> int:
    pwd = os.environ.get("DEPLOY_PASS", "")
    if not pwd:
        print("缺少 DEPLOY_PASS")
        return 2

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, username=USER, password=pwd, timeout=20, banner_timeout=30)
    sftp = ssh.open_sftp()

    print("== 1. 备份数据库（建表前先留一份） ==")
    run(ssh, "cp /opt/tax-data/app.db /opt/tax-data/app.db.bak-qa-$(date +%m%d%H%M) 2>/dev/null; ls -lh /opt/tax-data/ | tail -3")

    print("== 2. 上传后端文件 ==")
    for rel in FILES:
        local = os.path.join(r"D:/qing_zhuomian_/草稿区/1/tax-credit-agent", rel)
        remote = posixpath.join(ROOT, rel)
        sftp.put(local, remote)
        print(f"  ↑ {rel}")

    print("== 3. 重启服务（init_db 会 create_all 建三张新表） ==")
    run(ssh, "systemctl restart tax-api && sleep 2 && systemctl is-active tax-api")

    print("== 4. 确认表已建 ==")
    run(ssh, "sqlite3 /opt/tax-data/app.db \".tables\" 2>/dev/null | tr -s ' ' '\\n' | grep qa_ || python3 -c \"import sqlite3;c=sqlite3.connect('/opt/tax-data/app.db');print([r[0] for r in c.execute(\\\"select name from sqlite_master where type='table' and name like 'qa_%'\\\")])\"")

    print("== 5. 上传前端 dist ==")
    run(ssh, f"rm -rf {REMOTE_WWW} && mkdir -p {REMOTE_WWW}")
    count = upload_dir(sftp, DIST, REMOTE_WWW)
    print(f"  已上传 {count} 个文件")

    print("== 6. 自检 ==")
    run(ssh, "curl -s -o /dev/null -w '首页 %{http_code}\\n' http://127.0.0.1/")
    run(ssh, "curl -s -o /dev/null -w '会话接口(未登录应401) %{http_code}\\n' http://127.0.0.1/api/v1/qa/sessions")

    sftp.close()
    ssh.close()
    print("== 完成 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())
