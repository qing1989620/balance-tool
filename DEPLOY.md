# 部署手册：前端 Vercel + 后端自有服务器

## 架构

```
用户浏览器
   │
   ├─ https://www.fruitscope.cn        → Vercel（前端静态）
   │
   └─ https://api.fruitscope.cn        → 你的服务器
         nginx (443) → uvicorn (8000) → SQLite / Postgres
```

为什么这样分：Vercel 的 Serverless 文件系统是临时的，SQLite 写进去重启就丢；而 Python 函数在该项目上始终未能创建。自有服务器有持久磁盘，一次配置长期稳定。

---

## 一、服务器准备

**配置**：1 核 2G 足够（当前是纯 CRUD + 轻量计算，没有并发压力）。

**系统**：Ubuntu 22.04 / 24.04。

### 1. 基础环境

```bash
# 更新并装依赖
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.12 python3.12-venv python3-pip nginx git ufw

# 防火墙：只开 22 / 80 / 443
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable
```

### 2. 拉代码

```bash
sudo mkdir -p /srv && cd /srv
sudo git clone https://github.com/qing1989620/game-1.git tax-credit
sudo chown -R $USER:$USER /srv/tax-credit
cd /srv/tax-credit
```

### 3. 虚拟环境与依赖

```bash
cd /srv/tax-credit
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> 如果之后要用 AI 问答，再补一句：
> `pip install "pydantic-ai-slim[openai]>=2.78,<3" openai>=1.60`
> 不装也能跑，问答会自动降级为规则检索。

### 4. 环境变量

```bash
cd /srv/tax-credit
cat > .env <<'EOF'
# 数据库：服务器有磁盘，SQLite 也能持久；用户多了再换 Postgres
DATABASE_URL=
# AI 问答（可选，不填则降级）
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
TAX_AGENT_PROVIDER=deepseek
TAX_AGENT_MODEL=deepseek-flash
# 允许的前端域名（逗号分隔，不要带结尾斜杠）
CORS_ORIGINS=https://www.fruitscope.cn,https://fruitscope.cn
EOF
chmod 600 .env
```

**邮箱验证（注册 / 验证码登录 / 找回密码）**：默认未开通，相关接口会明确返回 503。配置 SMTP 后追加：

```bash
cat >> .env <<'EOF'
EMAIL_PROVIDER=smtp
EMAIL_SMTP_HOST=smtp.qq.com
EMAIL_SMTP_PORT=465
EMAIL_SMTP_USER=your@qq.com
EMAIL_SMTP_PASSWORD=你的SMTP授权码   # 不是邮箱登录密码
EMAIL_SMTP_FROM=your@qq.com
EMAIL_SMTP_SSL=true
EMAIL_SMTP_STARTTLS=false
EMAIL_CODE_TTL_SECONDS=300
EMAIL_RESEND_INTERVAL_SECONDS=60
EMAIL_DAILY_LIMIT_PER_ADDRESS=10
EMAIL_REQUIRE_FOR_REGISTER=true
EMAIL_DEV_MODE=false
EOF
```

QQ/163 邮箱需要先在网页端开启 SMTP 并生成授权码；企业邮箱把 host/port 换成服务商给的地址。改完 `sudo systemctl restart tax-api`，用注册页实测收信。

**管理后台（/admin）**：首次启动时用下面两行种子管理员；建好后改这里不会重置已有密码。

```bash
cat >> .env <<'EOF'
ADMIN_USERNAME=admin
ADMIN_PASSWORD=换成强密码
EOF
```

**HTTPS（备案前的过渡）**：`deploy/_deploy_ip.py` 会在 `/etc/nginx/ssl` 下生成一张 **IP 自签证书**（SAN=47.95.158.86，10 年），nginx 同时监听 80/443。`https://47.95.158.86` 链路是 TLS 加密的，但浏览器会提示"不安全"，需要点"继续访问"；备案后用 `certbot` 换正式证书，nginx 配置不用改。

**注意**：`DATABASE_URL` 留空时，代码会用 `backend/data/app.db`（服务器上是持久的）。如果要上 Postgres：

```bash
sudo apt install -y postgresql
sudo -u postgres psql -c "CREATE USER tax WITH PASSWORD '换成强密码';"
sudo -u postgres psql -c "CREATE DATABASE taxdb OWNER tax;"
# 然后 .env 里填：
# DATABASE_URL=postgresql://tax:密码@127.0.0.1:5432/taxdb
```

### 5. systemd 常驻

```bash
sudo tee /etc/systemd/system/tax-credit.service > /dev/null <<'EOF'
[Unit]
Description=Tax Credit Agent API
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/srv/tax-credit/backend
EnvironmentFile=/srv/tax-credit/.env
ExecStart=/srv/tax-credit/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo chown -R www-data:www-data /srv/tax-credit/backend/data
sudo systemctl daemon-reload
sudo systemctl enable --now tax-credit
sudo systemctl status tax-credit --no-pager
```

验证本机：

```bash
curl http://127.0.0.1:8000/api/v1/health
# 期望 {"status":"ok","service":"tax-credit-agent","version":"0.2.0"}
```

### 6. nginx 反代

```bash
sudo tee /etc/nginx/sites-available/tax-credit > /dev/null <<'EOF'
server {
    listen 80;
    server_name api.fruitscope.cn;

    client_max_body_size 8m;
    proxy_read_timeout 60s;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/tax-credit /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

### 7. HTTPS

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d api.fruitscope.cn
```

certbot 会自动改 nginx 配置并续期。

**DNS 要先配**：在你的域名服务商加一条 A 记录，`api` 指向服务器公网 IP，等生效再跑 certbot。

---

## 二、前端切换到独立后端

1. Vercel → 项目 → Settings → Environment Variables → 新增：
   ```
   VITE_API_BASE_URL = https://api.fruitscope.cn
   ```
2. Deployments → Redeploy（环境变量必须重新部署才生效）

前端代码里 `api.ts` 会自动拼成 `https://api.fruitscope.cn/api/v1/...`。

---

## 三、上线验证清单

按顺序走，每一步都要过：

| # | 检查 | 期望 |
|---|---|---|
| 1 | `curl https://api.fruitscope.cn/api/v1/health` | `{"status":"ok",...}` |
| 2 | 浏览器打开 `https://www.fruitscope.cn/` | 登录页正常显示 |
| 3 | 注册一个账号 | 成功跳转到工作台 |
| 4 | **刷新页面再登录** | 仍能登录（验证数据持久化） |
| 5 | 填收入、孩子数，点保存 | 扣除体检出数 |
| 6 | 浏览器控制台看 Network | 请求打到 `api.fruitscope.cn`，无 CORS 报错 |

第 4 步最关键——它证明数据真的落盘了，不是存在内存里。

如果第 6 步报 CORS，检查 `.env` 里 `CORS_ORIGINS` 是否包含 `https://www.fruitscope.cn`（必须带 https、不带结尾斜杠），改完 `sudo systemctl restart tax-credit`。

---

## 四、日常运维

```bash
# 更新代码
cd /srv/tax-credit && git pull && source .venv/bin/activate && pip install -r requirements.txt
sudo systemctl restart tax-credit

# 看日志
sudo journalctl -u tax-credit -f

# 备份数据库（SQLite）
cp /srv/tax-credit/backend/data/app.db /backup/app-$(date +%F).db

# 备份数据库（Postgres）
pg_dump -U tax taxdb | gzip > /backup/tax-$(date +%F).sql.gz
```

建议加一条 crontab 每天凌晨备份：

```bash
0 3 * * * cp /srv/tax-credit/backend/data/app.db /backup/app-$(date +\%F).db
```

### 政策原文自动检测（已配置，2026-12-06）

每天 07:30 抓一次 29 份政策原文，算正文指纹，与上一次快照比对，结果写进
`backend/data/policy_watch_state.json`（运行时文件，已 gitignore）。**只报警，不改规则库**。

```bash
# 单元文件
/etc/systemd/system/tax-policy-watch.service
/etc/systemd/system/tax-policy-watch.timer

# 查看下次运行时间
systemctl list-timers tax-policy-watch.timer

# 立刻跑一次（约 10 秒，28–29 个页面）
systemctl start tax-policy-watch.service
journalctl -u tax-policy-watch.service -n 20 --no-pager

# 结果也会出现在「政策时间线」页的「每日自动检测」区块
```

失败排查：某份原文抓不到会记进 `errors` 且**保留上次快照**，不会误报"新增"；
如果长期 404，说明政策原文链接失效（`c-iit-law` 就遇到过，已从 gov.cn 换到税务总局页面），
去 `backend/data/policies_corpus/index.json` 与 `scripts/crawl_policies.py` 同步改 `url`。

---

## 五、Vercel 侧的清理

前端站点现在是纯静态，`vercel.json` 已简化。之前为混合部署加的 `api/` 目录、`functions` 配置都已移除，避免再次触发 `unused_function` 那类构建错误。

如果 Vercel 项目之前把 Root Directory 设成了 `frontend`，保持即可——现在只部署前端，这样反而正确。

---

## 六、如果不想租服务器

备选：Railway / Render 直接部署后端（配置已备好，`Procfile` 和 `railway.json` 都在仓库里）。免费额度够演示，缺点是冷启动慢、长期成本高。

自有服务器更可控，推荐前者。

---

## 四、本次实际部署记录（2026-12-05）

### 服务器
| 项 | 值 |
|---|---|
| 实例 | 阿里云 ECS `i-2zedhkvx7q99ag7onrsu`（名称 `iZ2zedhkvx7q99ag7onrsuZ`），华北2（北京） |
| 规格 | 2 vCPU / 2 GiB / 40 G 系统盘 / 3 Mbps（`ecs.e-c1m1.large`） |
| 系统 | Ubuntu 26.04 LTS，Python 3.14.4 |
| 公网 IP | 47.95.158.86 |
| 私网 IP | 172.21.119.155 |
| 到期 | 2027-12-05 23:59:59（包年包月） |
| 安全组 | `sg-2zefphlo9exqaqrzkavm`（入方向需放行 22 / 80 / 443） |
| VPC / 交换机 | `vpc-2zei1o9t1csziu9axgrte` / `vsw-2zermxrmdzdc2a29s8mr8` |
| 代码来源 | `origin` = `github.com/qing1989620/balance-tool.git`（**不是** game-1.git） |

### 目录与服务
| 用途 | 路径 / 名称 |
|---|---|
| 代码 | `/opt/tax-credit-agent`（git clone，跟 main 分支） |
| 虚拟环境 | `/opt/venv` |
| 数据（SQLite） | `/opt/tax-data/app.db`，属主 `www-data` |
| 环境变量 | `/opt/tax-credit-agent/backend/.env`，`600 www-data` |
| 后端服务 | `tax-api.service` → `127.0.0.1:8000`，1 worker |
| 反向代理 | nginx `:80`，`/api/` → `127.0.0.1:8000` |
| 一键更新 | `/opt/deploy.sh` |

两个部署期踩过的坑：
1. `requirements.txt` 漏了 `sqlalchemy`，全新机器启动即失败（已修）。
2. `.env` 若为 `600 root`，以 `www-data` 运行的服务读不到，报 `PermissionError`（已 `chown www-data`）。

### 前端与 API 的连接方式
Vercel 侧用 **同源反向代理**，浏览器只访问 `https://www.fruitscope.cn/api/*`：

```json
"rewrites": [
  { "source": "/api/:path*", "destination": "http://47.95.158.86/api/:path*" },
  { "source": "/(.*)", "destination": "/index.html" }
]
```

这样做的三个好处：不触发 HTTPS→HTTP 混合内容拦截、不需要 CORS 白名单、
目标 Host 是 IP 因而不受域名备案拦截影响。代价是流量绕一次 Vercel，适合当前阶段。

### 待办
1. **阿里云安全组放行入方向 TCP 80 / 443**（当前 80 不通，Vercel 代理会超时）。
2. 域名备案完成后，把 `api.fruitscope.cn` A 记录指向 47.95.158.86，
   用 `certbot --nginx -d api.fruitscope.cn` 签证书，再把 Vercel 的 destination 换成
   `https://api.fruitscope.cn/api/:path*`，去掉绕行。
3. root 口令曾在聊天中明文出现，部署完成后应立即更换，并建议改用密钥登录。
