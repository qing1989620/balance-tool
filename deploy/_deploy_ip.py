# -*- coding: utf-8 -*-
"""IP 直连部署：上传前端 dist + nginx 配置，并启用。

用法：DEPLOY_PASS=xxx python _deploy_ip.py
放仓库外使用亦可；密码只从环境变量 DEPLOY_PASS 读取，不入库。
"""
from __future__ import annotations

import os
import posixpath
import sys

import paramiko

HOST = "47.95.158.86"
USER = "root"
LOCAL_DIST = r"D:/qing_zhuomian_/草稿区/1/tax-credit-agent/frontend/dist"
LOCAL_CONF = r"D:/qing_zhuomian_/草稿区/1/tax-credit-agent/deploy/nginx-tax-credit.conf"
REMOTE_ROOT = "/var/www/tax-credit"
REMOTE_CONF = "/etc/nginx/sites-available/tax-credit"


def run(ssh, cmd: str) -> str:
    _, out, err = ssh.exec_command(cmd, timeout=120)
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
        print("缺少 DEPLOY_PASS 环境变量")
        return 2

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, username=USER, password=pwd, timeout=20, banner_timeout=30)
    sftp = ssh.open_sftp()

    print("== 1. 备份现有 nginx 配置 ==")
    run(ssh, "cp -r /etc/nginx/sites-available /etc/nginx/sites-available.bak-ip-$(date +%m%d%H%M) 2>/dev/null; true")

    print("== 2. 上传前端 dist ==")
    run(ssh, f"rm -rf {REMOTE_ROOT} && mkdir -p {REMOTE_ROOT}")
    count = upload_dir(sftp, LOCAL_DIST, REMOTE_ROOT)
    print(f"  已上传 {count} 个文件")

    print("== 2b. 自签 HTTPS 证书（不存在才生成） ==")
    run(
        ssh,
        "if [ ! -f /etc/nginx/ssl/tax-credit-selfsigned.crt ]; then "
        "mkdir -p /etc/nginx/ssl && "
        "openssl req -x509 -nodes -newkey rsa:2048 -days 3650 "
        "-keyout /etc/nginx/ssl/tax-credit-selfsigned.key "
        "-out /etc/nginx/ssl/tax-credit-selfsigned.crt "
        "-subj '/CN=47.95.158.86' "
        "-addext 'subjectAltName=IP:47.95.158.86' && "
        "chmod 600 /etc/nginx/ssl/tax-credit-selfsigned.key; fi",
    )

    print("== 3. 上传并启用 nginx 配置 ==")
    sftp.put(LOCAL_CONF, REMOTE_CONF)
    run(ssh, "rm -f /etc/nginx/sites-enabled/default")
    run(ssh, f"ln -sf {REMOTE_CONF} /etc/nginx/sites-enabled/tax-credit")
    run(ssh, "nginx -t")

    print("== 4. 平滑重载 ==")
    run(ssh, "systemctl reload nginx")

    print("== 5. 本机自检 ==")
    run(ssh, "curl -s -o /dev/null -w '首页 HTTP %{http_code}\\n' http://127.0.0.1/")
    run(ssh, "curl -s -o /dev/null -w 'API  HTTP %{http_code}\\n' http://127.0.0.1/api/openapi.json")
    run(ssh, "curl -sk -o /dev/null -w 'HTTPS %{http_code}\\n' https://127.0.0.1/api/v1/health")

    print("== 完成：http://47.95.158.86 ==")
    sftp.close()
    ssh.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
