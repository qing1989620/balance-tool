# 财税日报与社区

日报公开入口为 /?page=daily，登录后可访问 /?page=forum。资料库只保存白名单同源页面的标题、出处、日期与原文节选，检索不使用社区帖子和生成案例。办税问答只摘答复。管理员在用户管理中处理举报，拥有用户管理权限的账号可审核。

## 生产环境

将以下两个单元安装到 /etc/systemd/system，执行 systemctl daemon-reload 和 systemctl enable --now tax-daily.timer。首次或手动补发用 systemctl start tax-daily.service。同一天已有期次时跳过。可用 journalctl -u tax-daily.service 核对各期抓取统计。停用用 systemctl disable --now tax-daily.timer。

### tax-daily.service
```ini
[Unit]
Description=Tax policy daily publication
After=network-online.target tax-api.service
Wants=network-online.target
StartLimitIntervalSec=7200
StartLimitBurst=3

[Service]
Type=oneshot
User=www-data
Group=www-data
WorkingDirectory=/opt/tax-credit-agent/backend
EnvironmentFile=/opt/tax-credit-agent/backend/.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/venv/bin/python -m app.daily
TimeoutStartSec=900
Restart=on-failure
RestartSec=1200
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/opt/tax-data
MemoryMax=512M
```

### tax-daily.timer
```ini
[Unit]
Description=Publish the tax daily at 07:00 China time

[Timer]
OnCalendar=*-*-* 07:00:00 Asia/Shanghai
Persistent=true
AccuracySec=30s
Unit=tax-daily.service

[Install]
WantedBy=timers.target
```

每天检查 12 个栏目的首页，首次及库存不足时补采上海市税务局历史栏目，按链接和规范化标题去重。首次生成今天及此前 7 天共 8 期，缺期或不足 20 篇时自动补编。每期目标 22 篇，少于 20 篇不发。只选刊期及以前 240 天内的原文，优先当日和近一周未推荐的资料。补编时间与原文发布日期分列。无新增时从旧资料选读，全部来源不可用时保留上一期并延迟重试。DeepSeek 使用用户端政策问答服务的环境配置，仅向模型提交公开文章材料，不带社区内容。模型不可用时展示阅读练习。用量按 llm_daily 记录，不扣个人积分。

本地运行应先设置独立的 DATABASE_URL 和 TAX_AGENT_PROVIDER=test，然后从 backend 运行 python -m app.daily。
