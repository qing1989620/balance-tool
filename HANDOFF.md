# 项目交接卡

> 生成方式：只读扫描工作区（目录结构 / README / 配置文件 / 代码 / git）。未修改任何其他文件。
> 扫描时点：2026-12-05 · 分支 `main` · 最新提交 `c420a0e` · 工作区干净（`git status` 无输出）
> 原则：事实优先；无法从仓库内证实的一律标注 **待确认**。

## 1. 项目一句话目标

把中国财税政策从"看不懂的文件"变成"可计算、可推演、可复核的决策"：

- **B 端（企业 / 代账机构）**：官方系统告诉你"现在几级、能退多少"，本工具告诉你"**先补缴还是先申请，哪条路净现金流最大**"。
- **C 端（个人纳税人）**：个税 App 告诉你"能扣多少"，本工具告诉你"**漏了哪几项、什么时候必须办、办错损失多少**"。

平台名：**税无遗策**（政策适配与利益推演）。硬约束是"模型只解释、引擎才算数"。

## 2. 当前阶段

**开发基本完成 + 已上线试运行（灰度），尚未验收。**

- 功能闭环：注册登录 → 建档 → 信用体检 / 退税测算 / 联合决策 / 政策问答 / 个人工作台，前后端已打通。
- 线上可访问：Vercel 前端 + 阿里云 ECS 后端，浏览器经 Vercel 同源反代访问 `/api/*`。
- 未完成项集中在**部署合规**（域名备案）、**运维**（备份）、**学术效度**（PCI 与人工评分相关性未达自定门槛），不阻塞演示，阻塞"正式上线"。

## 3. 工作区与关键目录

- **工作区根目录**：`tax-credit-agent/`（绝对路径 `D:/qing_zhuomian_/草稿区/1/tax-credit-agent`；上一级 `草稿区/1/` 只放了选题、立项方案与两份原始 docx，不属于代码库）
- **关键目录及作用**：

| 目录 | 作用 |
|---|---|
| `backend/app/` | FastAPI 装配、路由（`api/v1/`）、配置（`core/`）、ORM 模型（`models/`）、请求体（`schemas/`） |
| `backend/engine/` | **确定性计算引擎**，12 个纯函数模块。所有数值只在这里产生 |
| `backend/agents/` | LLM 层（2 个 Agent：`tax_calc`、`tax_qa`），只做意图理解与解释 |
| `backend/rules/` | 政策规则库 JSON（`credit` / `refund` / `individual` / `employer` 四份，带文号与时效） |
| `backend/data/` | SQLite（`app.db`）、政策语料（`policies_corpus/` 30 个文件）、结构化结果（`structured/` 29 份）、分析报告 |
| `backend/pipelines/` | 采集清洗链路（中文数字归一化、条款切分、要素抽取） |
| `backend/tests/` | 5 个测试文件，**72 项全部通过**（本次实测 0.75s） |
| `frontend/src/` | React 19 + TypeScript + Vite。`pages/` 页面、`components/`、`motion/` 动效库、`data/` 政策数据 |
| `build/` | 《项目原理文档》构建：`build_doc.py` 装配 + `sec_*.py` 章节 + `omml.py` 公式转 Word 原生 OMML |
| `docs/` | 截图、过程文档（技术全景 / 数据管道 / 模型评估）、**《项目原理文档》docx + pdf** |
| `papers/` | 论文拆解结论、经济学机制融入方案、论文清单 |
| `scripts/` | 抓取、PCI 校准与效度验证、政策页截图、本地启动脚本 |

- **不要删除 / 不要改动**：
  - `backend/data/app.db`（+ `-wal` / `-shm`）：本地用户数据，已被 `.gitignore` 忽略，**删了不可恢复**。
  - `backend/.env`：含真实 `DEEPSEEK_API_KEY`（当前已设置，长度 35），**不进仓库**。
  - `papers/pdf/`：69 MB 论文全文，被 gitignore，**本地可能是唯一副本**。
  - `frontend/node_modules/`：重装成本高，先看 `package-lock.json` 再动。
  - `docs/*.pdf`、`scripts/_raw/`：构建/抓取产物，gitignore 内，删掉需要重跑才能回来。

## 4. 已完成

1. **双引擎架构落地**：`backend/engine/`（credit / refund / cashflow / credit_plan / individual / employer / pci / policy_funnel / policy_graph / econ_curves / rule_audit / models）+ `backend/agents/`（仅 2 个 Agent），共 **46 个接口**注册在 `backend/app/api/v1/router.py`。
2. **用户系统**：注册 / 登录 / 登出 / 会话，scrypt 加盐存密码、32 字节 token 存表、14 天过期、按 `user_id` 强制隔离、审计日志含 IP。见 `backend/app/api/v1/auth.py`、`backend/app/core/security.py`、`backend/app/models/user.py`。
3. **B 端三件套**：信用体检（起评分 + 扣分 + 不可评 A 阻断）、留抵退税测算（五项资格 + 行业分档 + 计算轨迹）、三路径联合决策（不修复 / 即时补缴 / 守信加分后）。见 `backend/engine/credit.py`、`refund.py`、`cashflow.py`。
4. **C 端能力**：七项专项附加扣除体检、年度汇算试算、年终奖两种计税对比、个人养老金、灵活就业参保、重点群体优惠。见 `backend/engine/individual.py`、`frontend/src/pages/CPortal.tsx`。
5. **三个可计算模型**：M1 政策复杂度指数 PCI（18 份语料排名）、M2 信用时点决策（有限期状态枚举求最优停时）、M3 触达漏斗（蒙特卡洛 P10/P50/P90）。见 `backend/engine/pci.py`、`credit_plan.py`、`policy_funnel.py`，结果在 `backend/data/pci_report.json`。
6. **首页堆叠轮播 + 政策解读页**：7 张真实政策官方截图（`frontend/public/policies/`），点击进入解读页。见 `frontend/src/components/StackCarousel.tsx`、`pages/PolicyDetail.tsx`、`data/policyMedia.ts`。
7. **移动端适配 + 错误中文化**：顶栏 + 侧滑抽屉 + 遮罩替代横向滚动导航；状态码→中文映射、GET 重试 2 次 / POST 1 次 / 注册 0 次、20 秒超时。见 `frontend/src/styles.css`、`frontend/src/api.ts`。
8. **DeepSeek 接入 + 真实连通性探测**：探测 `/models` 而非只看 key 是否存在，60 秒缓存。见 `backend/agents/diagnostics.py`、`GET /api/v1/llm/health?force=true`。
9. **《项目原理文档》v1.2**：**102 页、94 个公式、17 章 + 4 附录**，含经济学六条曲线与参数锚点表。产物 `docs/项目原理文档.docx` / `.pdf`，构建入口 `build/build_doc.py`。
10. **部署落地**：Vercel 静态前端 + 阿里云 ECS 后端（`/opt/tax-credit-agent`、systemd `tax-api.service`、nginx `:80`），Vercel `rewrites` 把 `/api/*` 反代到 IP。见 `vercel.json`、`DEPLOY.md` 第四节。

## 5. 进行中 / 未完成

1. **域名备案未完成** → 后端只能用 `http://47.95.158.86` 经 Vercel 反代，跨境链路抖动会报 502 `ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR`。卡在备案审批，不是代码问题。
2. **规则库覆盖率低**：规则型文件建模 3 / 19（15.8%），量化要素建模率 4.5%。卡在"业务含义必须人工确认"，抽取器判断不了"50 万元"是门槛还是别的条件。
3. **数据库无自动备份**：`/opt/tax-data/app.db` 单点，crontab 未配。卡在运维未排期。
4. **政策长廊截图不全**：轮播 7 张（`b-01/b-02/b-04/b-05/b-06/c-04/c-06`），长廊共 12 条，差 5 张。卡在需逐页人工核对截图与文号。
5. **PCI 效度未达标**：与 5 位评分者人工均分 Spearman 仅 **0.515**（自定门槛 0.6），已定性诊断"PCI 只测结构复杂度、不测概念抽象度"，卡在需新增术语抽象度指标后重跑。
6. **账号安全**：服务器 root 口令曾在聊天中明文出现，尚未更换，也未改密钥登录。
7. **用户系统缺口**：邮箱验证、找回密码均未实现（`README.md` 已注明留待后续）。

## 6. 下一步（按优先级）

1. **止血安全与数据**：换 root 口令 + 改密钥登录；给 `/opt/tax-data/app.db` 配每日 3:00 备份并**验证能恢复**（只备份不验证等于没备份）。
2. **解除 502 根因**：备案通过后把 `api.fruitscope.cn` A 记录指向 `47.95.158.86`，`certbot --nginx -d api.fruitscope.cn` 签证书，再把 `vercel.json` 与 `frontend/vercel.json` 的 destination 换成 `https://api.fruitscope.cn/api/:path*`，去掉绕行。
3. **补齐 5 张政策截图**，让首页轮播与政策长廊数据一致（`frontend/src/data/policyMedia.ts` 与 `policies.ts` 对账）。
4. **修 PCI 效度**：加术语抽象度指标（而非调权重），重跑 `scripts/validate_pci.py`，把新数值同步进 `README.md` 与 `docs/模型评估.md`。
5. **规则库扩面**：按 `GET /api/v1/analysis/audit` 的未建模清单，优先补"年终奖 / 延迟退休 / 劳动争议"三份规则 JSON（前两者 `individual_rules.json` 已有部分字段，先对账再动手）。

## 7. 关键文件清单

| 文件路径 | 作用 | 是否可改 | 注意事项 |
|---|---|---|---|
| `README.md` | 对外总说明、定位、模型结论 | 可改 | **部分数字已过时**：写"测试 53 项"（实际 72）、"未建模清单"与 `backend/rules/` 实际不符 |
| `DEPLOY.md` | 部署手册 | 可改 | 前半是通用模板（路径 `/srv`），**第四节才是真实部署**（路径 `/opt`），两处路径不一致 |
| `HANDOFF.md` | 本交接卡 | 可改 | 交接完成后由接手人更新 |
| `backend/app/core/config.py` | 配置中心（端口、CORS、LLM、PNA 开关） | 可改 | 改环境变量名必须保留 `AliasChoices` 双名兼容；`app_version` 目前 `0.2.0` |
| `backend/app/core/db.py` | 建表 + 手写轻量迁移 `_migrate_lightweight()` | **谨慎** | 不是 Alembic。新增字段必须同步加 DDL，否则线上 500 |
| `backend/app/main.py` | 应用装配、CORS、启动建表 | 可改 | `.env` 定位为 `backend/.env`（`Path(__file__).parents[1]`），挪目录即读不到 |
| `backend/engine/*.py` | 全部数值计算 | 可改，但**必须回归** | 改任何口径都要跑 `pytest -q`（72 项） |
| `backend/agents/tax_qa.py` / `tax_calc.py` | LLM 问答与解释 | 可改 | **不得让模型参与数值**；改调用要保留 timeout / retries |
| `backend/rules/*.json` | 政策规则库 | **谨慎** | 每条须带文号 + 生效日；改完核对 `meta` 版本与 `GET /rules/summary` |
| `backend/pipelines/extract.py` | 中文数字归一化 + 要素抽取 | 可改 | 中文数值归一化是关键，改坏会漏掉全部税率 |
| `frontend/src/api.ts` | API 客户端、错误中文映射、重试策略 | 可改 | 重试次数与超时策略集中在此；注册**故意不重试** |
| `frontend/src/App.tsx` | 页面路由、侧栏、品牌、门禁 | 可改 | 新增页面必须同时改 `PageKey` + `VALID_PAGES` + `NAV_GROUPS` 三处 |
| `frontend/src/types.ts` | 类型与 `emptyProfile()` | 可改 | **`emptyProfile()` 必须全空**，禁止重新塞示例数据 |
| `frontend/src/styles.css` | 全部样式与设计令牌 | **谨慎** | 媒体查询块**必须放文件末尾**，否则被基础样式反向覆盖（踩过） |
| `vercel.json` / `frontend/vercel.json` | 反代目标与 SPA 回退 | **谨慎** | 两份内容需保持一致；IP 硬编码，备案后要换 |
| `build/build_doc.py` + `build/sec_*.py` | 文档装配与章节内容 | 可改 | 依赖本机 LibreOffice（`C:\Program Files\LibreOffice`）；公式编号按"章-序"自动分配 |
| `backend/tests/` | 引擎/模型/管道回归 | 可改 | 新增计算口径必须补测试，别只改代码 |

## 8. 规则与约束

- **代码 / 写作风格**
  - Python 用 `from __future__ import annotations` + 类型注解；纯函数放 `engine/`，不 import FastAPI。
  - 注释写"为什么"，不写"是什么"；中文注释。
  - 前端不硬编码颜色，一律用 `frontend/src/styles.css` 的 `:root` 令牌。
  - 文档用中文，公式走 LaTeX → OMML，不贴图片公式。

- **禁止事项**
  1. **禁止让模型做算术**：数值只能来自 `backend/engine/`，LLM 仅解释。
  2. **禁止碰真实涉税数据**：不接电子税务局、不申请乐企直连。
  3. **禁止造数据**：新用户不得出现任何示例/虚构档案；业务页有 `ProfileGate` 门禁，不要绕过。
  4. **禁止提交 `backend/.env`**、禁止把密钥写进代码或提交信息。
  5. **禁止在 Vercel 配 Python 函数**：该路径历史上始终 404，已放弃，别回头再试。
  6. **禁止 `rm -rf` / `git clean -fdx`**：会带走 `backend/data/app.db`、`papers/pdf/`。

- **依赖与环境**
  - Python **3.12**（`.python-version` / `runtime.txt` 均为 3.12）；服务器实为 3.14.4（DEPLOY 第四节记载）。
  - 本机解释器：`/c/Users/qing/.workbuddy/binaries/python/envs/default/Scripts/python.exe`（PATH 里的 Python 缺依赖）。
  - 后端依赖：`backend/requirements.txt`（含 `sqlalchemy>=2.0`、`pydantic-ai-slim[openai]`）。
  - 根目录 `requirements.txt`：给 Railway 用，**与 backend 那份不同**，不要互相覆盖。
  - 前端：React 19 / TS 5.8 / Vite 7，`npm ci` 走 `package-lock.json`。

- **必须遵守的规则**
  - 业务规则口径：住房租金必须**显式勾选** `has_housing_rent`，不得"没房贷=在租房"（曾导致空档案算出 18000 元）。
  - 提交前 `pytest -q` 必须全绿（当前 72 passed）。
  - 改动 `frontend/src` 后 `npm run build` 必须过（含 `tsc -b`）。
  - 线上更新只走 `/opt/deploy.sh`，不要手工 `git checkout` 改服务器文件。

## 9. 常用命令与验证方式

```bash
# ---------- 本地：后端 ----------
cd backend
/c/Users/qing/.workbuddy/binaries/python/envs/default/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
# 或直接跑脚本
powershell -File scripts/dev-backend.ps1

# ---------- 本地：前端 ----------
cd frontend && npm ci && npm run dev        # http://127.0.0.1:5173

# ---------- 测试（后端 72 项）----------
cd backend && python -m pytest -q

# ---------- 前端类型 + 构建 ----------
cd frontend && npm run build                # 产物 frontend/dist

# ---------- 文档构建（需 LibreOffice）----------
python build/build_doc.py                   # 输出 docs/项目原理文档.docx

# ---------- 健康检查 ----------
curl http://127.0.0.1:8000/api/v1/health
curl http://127.0.0.1:8000/api/v1/meta
curl "http://47.95.158.86/api/v1/health"
curl "http://47.95.158.86/api/v1/llm/health?force=true"   # 真实探测 DeepSeek /models

# ---------- 线上验证链路 ----------
curl -I https://www.fruitscope.cn/                        # 前端 200
curl -s https://www.fruitscope.cn/api/v1/health            # 经 Vercel 反代到后端

# ---------- 服务器运维 ----------
ssh root@47.95.158.86
systemctl status tax-api --no-pager
journalctl -u tax-api -f
nginx -t && systemctl reload nginx
/opt/deploy.sh                                             # 一键更新（DEPLOY.md 记载，内容待确认）
cp /opt/tax-data/app.db /opt/tax-data/backup/app-$(date +%F).db
```

## 10. 已知问题与坑

1. **两个 git remote，容易推错**：`origin` → `github.com/qing1989620/balance-tool.git`，`game` → `github.com/qing1989620/game-1.git`。而 `DEPLOY.md` 写的是从 `game-1.git` 克隆。**服务器实际拉哪个分支 → 待确认**。推错就是"本地改了、线上没变"。
2. **两份 `requirements.txt`**：根目录（Railway）与 `backend/`（生产）内容不同。历史上漏 `sqlalchemy` 导致全新机器启动即崩，两个文件都要看一眼。
3. **`.env` 必须在 `backend/.env` 且属主 `www-data`**：`main.py` 用 `Path(__file__).parents[1]/".env"` 定位；权限若是 `600 root`，systemd 下 `www-data` 读不到，报 `PermissionError`。
4. **Vercel 502 不是后端挂了**：`ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR` 是东京边缘节点 → 北京源站的跨境抖动，nginx 日志同一分钟常为 200。已加中文提示 + 自动重试，但**根因只能靠备案后直连域名解决**。
5. **备案未完成时不能用域名直连后端**：浏览器直接访问 `http://47.95.158.86` 会被拦，所以前端只能经 Vercel 同源反代。
6. **clone 下来会"缺文件"**：`docs/*.pdf`、`papers/pdf/`、`scripts/_raw/`、`papers/analysis/*.json` 都在 `.gitignore` 里，新账号没有这些，**不是丢失，是刻意不入库**。
7. **`styles.css` 媒体查询位置**：720px 块若写在基础样式之前，会被反向覆盖，移动端直接失效。改样式时把它留在文件末尾。
8. **SQLite 迁移是手写的**：`_migrate_lightweight()` 只有 `PRAGMA table_info` + `ALTER TABLE`，没有版本表。加字段忘改这里 → 线上 500，且只在旧库复现。
9. **`README.md` 有陈旧数据**：测试数（53→72）、"未建模文件清单"（与 `backend/rules/` 现状冲突）、目录树（缺 `build/`、`papers/`）。以代码为准，别以 README 为准。
10. **前端 `VITE_API_BASE_URL` 现在应当留空**：走同源反代。一旦在 Vercel 配了它，请求会绕过反代直连后端，反而可能触发 CORS / 混合内容拦截。
11. **本地 `.env` 的 CORS 白名单只有 localhost**：没有 `fruitscope.cn`，这是对的（生产走同源代理，不需要跨域）。别以为漏配。

## 11. 新账号接手注意事项

- **先读哪些文件（按顺序）**
  1. `README.md` —— 全貌、定位、三个模型的结论与"不能破的边界"。
  2. `DEPLOY.md` **第四节** —— 真实拓扑（`/opt` 路径、systemd、nginx、反代）。前三节是通用模板，别照抄。
  3. `backend/app/core/config.py` —— 全部环境变量与默认值，比文档准。
  4. `backend/engine/models.py` + `backend/app/schemas/requests.py` —— 数据结构，改接口前必看。
  5. `frontend/src/App.tsx` —— 页面清单、导航分组、建档门禁。
  6. `docs/技术全景.md`、`docs/模型评估.md` —— 自评与已知短板（含负面结果）。

- **不要先做什么**
  - 不要跑 `git clean` / `git checkout -- .`：会带走未入库的 DB、PDF、抓取原始数据。
  - 不要删 `backend/data/` 下任何东西；不要在没有备份时对 `/opt/tax-data/app.db` 执行迁移。
  - 不要把 `.env` 覆盖成 `.env.example`（会清空 `DEEPSEEK_API_KEY`）。
  - 不要在 Vercel 上尝试 Python 函数。
  - 不要为了"好看"给新用户预填任何示例数据 —— 上一轮就是因此返工。
  - 不要先改 `HANDOFF.md` 里标 **待确认** 的东西之前就动手部署。

- **有疑问先问什么**
  1. 服务器 `/opt/tax-credit-agent` 的 git remote 到底指向哪个仓库（`balance-tool` 还是 `game-1`）？这决定你 push 到哪里才算生效。
  2. 域名备案进度如何？决定 502 是继续忍还是马上根治。
  3. 这个项目的验收场景与截止时间（课程 / 大创 / 参赛）？决定优先级是先补文档还是先补功能。
  4. `47.95.158.86` 的 root 口令是否已更换？未换之前不要在共享环境里贴任何服务器输出。

## 12. 待确认问题

- [ ] 服务器 `/opt/tax-credit-agent` 的 git remote 指向（`balance-tool.git` 还是 `game-1.git`）——本地 `origin` 与 `DEPLOY.md` 记载不一致。
- [ ] `/opt/deploy.sh` 的实际内容与执行身份（DEPLOY.md 只记了路径，未记内容）。
- [ ] 阿里云安全组入方向 443 是否已放行（DEPLOY.md 待办写"80/443 当前 80 不通"，但线上 80 已通，状态可能已变）。
- [ ] `backend/data/app.db`（本地）里是否已有真实用户数据，还是只有开发期账号。
- [ ] `TAX_AGENT_MODEL` 生产用的是 `deepseek-flash` 还是 `deepseek-v4-pro`（本地为 `flash`；`/llm/health` 显示两个模型均可用）。
- [ ] 5 位 LLM 评分者的 prompt 与温度是否固定（影响 PCI 效度可复现性），见 `scripts/llm_rate_policies.py`。
- [ ] 项目性质与验收标准（课程作业 / 大创 / 竞赛）及截止时间，仓库内无记录。
