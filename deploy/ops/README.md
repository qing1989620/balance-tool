# 税无遗策运维中心

入口为 /admin → 运维中心。升级前已登录的管理员需退出后从 /admin 重新登录。前台普通登录签发的会话无运维权限。停用账号、撤销会话沿用平台数据库。手动变更仅允许当前登录会话在授权有效期内点选批准，无需重复输入密码。调度记录表示请求已交给 systemd，最终结果看“任务记录”。同一个 systemd 任务运行中重复调度不会启动第二个实例。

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

安装后通过 Unix 套接字 /run/tax-agent/ops.sock 与后端通信。上游演示后台、配置入口和通用执行器均未开放。tax-agent 仅获准调度列明的 systemd 单元。完整主机管理需单独登录云控制台。模型调用由 FastAPI 使用平台已配置的 DeepSeek 接口完成，无需给 Node 进程配置密钥。自然语言对话和诊断摘要会发送至 DeepSeek。不要在聊天框中发送凭据或客户资料。每个管理员独立管理对话。主管理员由 ADMIN_USERNAME 与管理员身份共同确定，在设置中建立子账号、分配权限、验证并替换运维专用 Key。私有目录 TAX_STUDIO_DIR 默认 /opt/tax-data/studio，需服务账号独占。对话和用量保存在数据库，附件和覆盖 Key 不在数据库备份内。文本附件仅在明确勾选后送往模型，此类请求禁用变更工具。直接点击按钮不调用模型。

每次后台登录默认只读。可查询资源、服务、健康状态、任务和版本。在账号权限上限内为当前登录单独授权 15 分钟。

- 平台档支持检查更新、发布、回滚、平台定时更新、备份、重启 API 和政策监测。
- 整机档还允许重载或重启 Nginx、刷新 DNS 缓存、维护 chrony、Cron、rsyslog 和日志轮转。没有任意 Shell 或主机文件写入接口。
- 只读档禁止上述调度。切换权限或到期会使旧待办失效，已经启动的任务和由主机独立运行的定时器不受影响。

模型只能使用已登记的诊断工具或提出审批请求。网关分别在创建及批准时检查会话授权。模型无权决定授权级别或批准变更。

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

## 目录工作区与站点发布

工作区沿用 upload 授权，私人办公区沿用 personal。两个空间分别按账号隔离。发布另需 publish 授权，主管理员在设置中分配。撤销发布授权会禁止后续更新和下线，停用账号前应先下线其不再需要的站点。原对话附件可从资源管理器导入为副本，副本和公开快照均占用空间。文件正文保存在 TAX_STUDIO_DIR/objects，数据库保存逻辑路径和版本。完整备份需要一并保存该目录和数据库，恢复时须保持两个快照一致。

在资源管理器选择子目录，点击“以此目录开始工作”启用文件 Agent。DeepSeek 的原生工具调用由服务端按 Pydantic 参数模型校验，每轮最多 6 次模型请求。目录列表和读取的文本会发给模型。模型可生成新目录和文件全文建议，应用时由服务端再次校验账号、路径、原始版本和容量。对话附带已勾选附件时仅开放读取工具。服务器参考目录只允许主管理员浏览，不能作为 Agent 的写入目标。

从独立目录发布静态页面时，使用 index.html 和相对资源路径。核对文件清单并排除内部材料后再公开。地址为 https://arllm.cn/api/v1/sites/<slug>/ 。静态页面以 CSP sandbox 运行，禁止访问主站存储、网络接口和外部资源。每个站点最多 300 个文件、64 MB，可重新发布或下线。网站运行不需要额外的系统进程。更换域名时同步检查静态页面内容安全策略的资源前缀和反向代理路径。

模型选择仅影响管理员对话。单价表位于 backend/app/api/v1/ops_agent.py 的 MODELS，按每十万 token 的闲时人民币单价配置。调整时核对 [DeepSeek 价格表](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) 和高峰时段倍率。
