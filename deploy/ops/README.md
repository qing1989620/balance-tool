# 税无遗策运维中心

入口为 /admin → 运维中心。升级前已登录的管理员需退出后从 /admin 重新登录。前台普通登录签发的会话无运维权限。停用账号、撤销会话沿用平台数据库。手动变更仅允许本人在 15 分钟内复核，使用平台管理员密码，验证失败五次后限流。调度记录表示请求已交给 systemd，最终结果看“任务记录”。同一个 systemd 任务运行中重复调度不会启动第二个实例。

## 部署到现有 Ubuntu 主机

沿用 /opt/tax-credit-agent 的 main 工作树、/opt/venv、/opt/backup-db.sh、/opt/tax-data、/var/www/tax-credit、tax-api、tax-policy-watch 和 nginx。安装前核对 job.py 路径、固定远端和健康检查域名。要求 Linux x64、systemd、sudo、git、rsync、curl、Python 3、pytest、httpx，及从 nodejs.org 下载并核对官方 SHASUMS256.txt 的 Node v24.15.0，解压在 /opt/node-v24.15.0-linux-x64。使用 root 所有的程序和部署脚本，禁止服务用户写入。生产密钥和数据库应限制访问。

上游 [site-agent-console](https://github.com/lym2128094758/site-agent-console) 固定至 73e461b6f10f4908e4ec01d17887d61781a2c8dc。上游文件单独安装，不随此仓库分发。以下在临时审查目录操作，OPS 指向从已审查提交导出的 deploy/ops 副本。切勿在定时任务中运行安装脚本。

```bash
git clone https://github.com/lym2128094758/site-agent-console.git console
mkdir -p "$OPS/upstream"
git -C console archive 73e461b6f10f4908e4ec01d17887d61781a2c8dc agent.js gateway.js store.js package.json | tar xf - -C "$OPS/upstream"
sudo bash "$OPS/install.sh"
sudo systemctl restart tax-api
sudo systemctl status tax-agent tax-api
```

安装后通过 Unix 套接字 /run/tax-agent/ops.sock 与后端通信。上游演示后台、配置入口和通用执行器均未开放。tax-agent 仅获准调度列明的 systemd 单元。完整主机管理需单独登录云控制台。默认支持中文快捷指令及 /status、/check、/backup、/restart、/reload、/policies、/deploy、/rollback、/enable、/pause。可选模型会发送运维指令给外部服务，需评估数据使用范围后在主机单独配置 /etc/tax-agent/model.env（root 所有，0600，SITE_AGENT_MODEL_DEEPSEEK 与可选 TAX_MODEL），再重启 tax-agent。严禁在指令中填写凭据。

## 发布与恢复

首次手工部署程序及静态资源后，先从后台检查更新。确认版本一致再批准开启自动更新。每 15 分钟检查一次 GitHub main（附加 0–50 秒抖动），仅允许快进。main 写权限等同应用发布权限，应限制写入并启用分支保护。部署脚本、敏感路径和 requirements.txt 等变更需要人工复核。在 tax-build 独立目录运行 pytest、npm ci 和构建，随后创建并检查数据库备份、切换程序和静态入口、重启 API 并检查健康状态。启动失败会尝试切回原提交和静态快照。手动回滚会暂停自动更新。回滚只恢复程序，数据库迁移应另行审核并确保向后兼容。回滚至不含运维中心的旧版后须通过云控制台维护。

```bash
systemctl list-timers tax-update.timer
journalctl -u tax-agent -u 'tax-job@*' -n 100
sudo systemctl disable --now tax-update.timer
sudo systemctl start tax-job@check.service
sudo systemctl start tax-job@rollback.service
```

以上为独立维护命令，按需选择。记录在 /var/lib/tax-ops，审批库在 /var/lib/tax-console，静态历史在 /var/lib/tax-ops/web。检查磁盘空间，清理时保留当前和上一版。独立安装的 /opt/tax-agent 不随 Git 更新。重新安装会使尚未审批的操作失效。
