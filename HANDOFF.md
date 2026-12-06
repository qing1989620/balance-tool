# 项目交接卡

> 生成方式：只读扫描工作区（目录结构 / README / 配置 / 代码 / git）+ 实跑回归与构建，未修改任何业务文件。
> 扫描时点：**2026-12-06** · 分支 `main` · 最新提交 `c2c3fea` · 工作区干净（`git status` 无输出）
> 实测数据：`pytest -q` **113 passed**（1.8s）· `npm run build` 通过（`tsc -b` + vite）
> 原则：事实优先；无法从仓库内证实的一律标注 **待确认**。

## 1. 项目一句话目标

把中国财税政策从"看不懂的文件"变成"可计算、可推演、可复核的决策"：

- **B 端（企业 / 代账机构）**：官方系统告诉你"现在几级、能退多少"，本工具告诉你"**先补缴还是先申请，哪条路净现金流最大**"。
- **C 端（个人纳税人）**：个税 App 告诉你"能扣多少"，本工具告诉你"**漏了哪几项、什么时候必须办、办错损失多少**"。

平台名：**税无遗策**（政策适配与利益推演）。硬约束是"模型只解释、引擎才算数"。

## 2. 当前阶段

**开发基本完成 + 已上线试运行（灰度），尚未验收。官网（对外落地页）已完成四轮视觉返工并上线。**

- 功能闭环：官网 → 注册登录 → 建档 → 信用体检 / 退税测算 / 联合决策 / 政策问答 / 个人工作台，前后端已打通。
- 线上可访问：`https://www.fruitscope.cn`（Vercel 前端 + 阿里云 ECS 后端，浏览器经 Vercel 同源反代访问 `/api/*`）。
- 上一版交接卡（`c420a0e`）之后一共 **20 个提交**，分两块：前 11 个是功能补全（政策监测、真实 OCR、手机号验证码、时间线/图谱/备查材料/月度报表、修复档位规则库驱动、侧边栏重构），后 9 个（`ca17020`→`c2c3fea`）全在**对外官网**：落地页、政务蓝金改版、深浅过渡带、背景纹样、税务主题背景大图、手机端图带。**这两块都没有改动后端口径**（`pytest` 始终 113 全绿）。
- 未完成项集中在**部署合规**（域名备案）、**运维**（备份）、**学术效度**（PCI 与人工评分相关性未达自定门槛），不阻塞演示，阻塞"正式上线"。

## 3. 工作区与关键目录

- **工作区根目录**：`tax-credit-agent/`（绝对路径 `D:/qing_zhuomian_/草稿区/1/tax-credit-agent`；上一级 `草稿区/1/` 只放选题、立项方案、两份原始 docx 与本机验证脚本，不属于代码库）
- **关键目录及作用**：

| 目录 | 作用 |
|---|---|
| `backend/app/` | FastAPI 装配、路由（`api/v1/`）、配置（`core/`）、ORM 模型（`models/`）、请求体（`schemas/`） |
| `backend/engine/` | **确定性计算引擎**，17 个纯函数模块（含 `ocr_parse` / `policy_watch` / `knowledge_graph` / `materials`）。所有数值只在这里产生 |
| `backend/agents/` | LLM 层（2 个 Agent：`tax_calc`、`tax_qa`），只做意图理解与解释 |
| `backend/rules/` | 政策规则库 JSON（`credit` / `refund` / `individual` / `employer` 四份，带文号与时效） |
| `backend/data/` | SQLite（`app.db`）、政策语料（`policies_corpus/` 30 个文件）、结构化结果（`structured/` 29 份）、分析报告 |
| `backend/pipelines/` | 采集清洗链路（中文数字归一化、条款切分、要素抽取） |
| `backend/tests/` | **11 个测试文件、113 项全部通过**（本次实测 1.8s） |
| `frontend/src/pages/` | 15 个页面（`PageKey` 同数量）；无 react-router，走 `?page=` 查询参数 |
| `frontend/src/portal/` | **对外官网**（独立分包）：`PortalPage.tsx` + `sections/`（6 章）+ `components/` + `decor/TaxArt.tsx`（背景大图）+ `portal.css` |
| `frontend/src/motion/` | 动效库（`motion.css` + `ScrollFX.tsx`）：横向滚动、固定叙事、逐字/乱码/流光等 |
| `frontend/src/data/` | 政策数据（`policies.ts` 12 条）、`nav.ts`（侧边栏信息架构）、`policyMedia.ts`（截图映射） |
| `build/` | 《项目原理文档》构建：`build_doc.py` 装配 + `sec_*.py` 章节 + `omml.py` 公式转 Word 原生 OMML |
| `docs/` | 截图、过程文档（技术全景 / 技术点盘点 / 数据管道 / 模型评估 / 算法建模）、**《项目原理文档》docx + pdf** |
| `papers/` | 论文拆解结论、经济学机制融入方案、论文清单 |
| `scripts/` | 抓取、政策变更检测（`policy_watch*.py`）、PCI 校准与效度验证、政策页截图、本地启动脚本 |

- **不要删除 / 不要改动**：
  - `backend/data/app.db`（+ `-wal` / `-shm`）：本地用户数据，已被 `.gitignore` 忽略，**删了不可恢复**。
  - `backend/.env`：含真实 `DEEPSEEK_API_KEY` 与**百度 OCR 密钥**，**不进仓库**。
  - `papers/pdf/`：69 MB 论文全文，被 gitignore，**本地可能是唯一副本**。
  - `frontend/public/screenshots/`：官网首屏与产品区用的**真实运行截图**（4 张）。不是设计稿，重截需要起后端 + 注入演示档案。
  - `frontend/node_modules/`：重装成本高，先看 `package-lock.json` 再动。

## 4. 已完成

1. **双引擎架构落地**：`backend/engine/`（17 个模块）+ `backend/agents/`（仅 2 个 Agent），共 **58 个路径 / 61 个接口**（实测 `app.openapi()`）注册在 `backend/app/api/v1/router.py`。
2. **用户系统**：注册 / 登录 / 登出 / 会话 + **手机号验证码登录**（`sms_provider` 默认 `none`，开关需 `sms_dev_mode && DEBUG` 才回传 `dev_code`）。scrypt 加盐、32 字节 token、14 天过期、按 `user_id` 强制隔离。见 `backend/app/core/security.py`、`models/user.py`。
3. **B 端三件套**：信用体检（起评分 + 扣分 + 不可评 A 阻断）、留抵退税测算（五项资格 + 行业分档 + 计算轨迹）、三路径联合决策（不修复 / 即时补缴 / 守信加分后）。**修复档位已改为规则库驱动**（`credit_impact.py` + `rules/credit_rules.json`），补齐 40% 档展示。
4. **C 端能力**：七项专项附加扣除体检、年度汇算试算、年终奖两种计税对比、个人养老金、灵活就业参保、重点群体优惠。见 `engine/individual.py`、`pages/CPortal.tsx`。
5. **三个可计算模型**：M1 政策复杂度指数 PCI（18 份语料排名）、M2 信用时点决策（有限期状态枚举求最优停时）、M3 触达漏斗（蒙特卡洛 P10/P50/P90）。见 `engine/pci.py`、`credit_plan.py`、`policy_funnel.py`。
6. **政策内容四件套**：政策长廊（12 条，`PolicyGallery.tsx`）、政策时间线（90 天内到期高亮，`PolicyTimeline.tsx`）、政策图谱（三层连线，`PolicyGraph.tsx`）、备查材料清单（`engine/materials.py`，结果并入综合报告 `Report.tsx`）。
7. **扫描录入（真实 OCR）**：接百度智能云实识别（`ocr_provider=baidu`），接口**必须登录**、每用户每日 30 次、单图 4 MB 上限；识别文本经 `engine/ocr_parse.py` 抽字段回填。见 `app/api/v1/ocr.py`、`core/ocr.py`、`components/OcrImport.tsx`。
8. **政策原文每日变更检测**：`scripts/policy_watch.py` 生成语料指纹，线上由 systemd `tax-policy-watch.timer` 每天 07:30 跑，状态写 `backend/data/policy_watch_state.json`。**只报警，不改规则库**——更新基线是人工动作（`--confirm`）。见 `DEPLOY.md` 第七节。
9. **对外官网（`frontend/src/portal/`）**：6 章（首页 / 平台能力 / 产品实况 / 推演旅程 / 政策底座 / 平台边界）+ 顶部导航 + 右侧章节导轨 + 页脚。匿名访客落根路径先看官网，`?view=portal` 任何时候可看。Lenis 平滑滚动 + GSAP ScrollTrigger，21 项动效清单。
10. **官网视觉四轮返工**：① 政务蓝金主题（衬线标题用 Noto Serif SC 按字子集 `frontend/public/fonts/portal-serif-sc.woff2`，22KB；真实截图卡；页脚只留邮箱）；② 深浅区块接缝改成 43px 短过渡带（oklab + 16 级色阶）；③ 背景纹样（点阵/蓝图/账页/颗粒/同心环）+ 推演旅程改仪表面板（`JourneyPipeline`）+ **税务主题背景大图**（`decor/TaxArt.tsx`：折线图 / 报表账页 / 分档阶梯）+ 章节大号描边编号；④ 手机端背景改"区块底部通铺图带"。
11. **侧边栏重构**：抽成 `components/Sidebar.tsx` + `data/nav.ts`，图标换语义图标（lucide），补 `aria-current`、`:focus-visible` 焦点环、44/48px 触屏目标、`dialog` 语义抽屉。
12. **《项目原理文档》v1.2**：**102 页、94 个公式、17 章 + 4 附录**，含经济学六条曲线与参数锚点表。产物 `docs/项目原理文档.docx` / `.pdf`，入口 `build/build_doc.py`。
13. **部署落地**：Vercel 静态前端 + 阿里云 ECS 后端（`/opt/tax-credit-agent`、systemd `tax-api.service`、nginx `:80` 反代 `/api/`），Vercel `rewrites` 把 `/api/*` 反代到 IP。见 `vercel.json`、`DEPLOY.md` 第四节。官网是 Vercel 按 `main` 自动构建，服务器**不托管前端**。

## 5. 进行中 / 未完成

1. **域名备案未完成** → 后端只能用 `http://47.95.158.86` 经 Vercel 反代，跨境链路抖动会报 502 `ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR`。卡在备案审批，不是代码问题。
2. **规则库覆盖率低**：规则型文件建模 3 / 19（15.8%），量化要素建模率 4.5%。卡在"业务含义必须人工确认"，抽取器判断不了"50 万元"是门槛还是别的条件。
3. **数据库无自动备份**：`/opt/tax-data/app.db` 单点，crontab 未配。卡在运维未排期。
4. **政策长廊截图不全**：`frontend/public/policies/` 只有 7 张（`b-01/b-02/b-04/b-05/b-06/c-04/c-06`），长廊数据 12 条，差 5 张。卡在需逐页人工核对截图与文号。
5. **PCI 效度未达标**：与 5 位评分者人工均分 Spearman 仅 **0.515**（自定门槛 0.6），已定性诊断"PCI 只测结构复杂度、不测概念抽象度"，卡在需新增术语抽象度指标后重跑。
6. **账号安全**：服务器 root 口令曾在聊天中明文出现，尚未更换，也未改密钥登录。
7. **用户系统缺口**：邮箱验证、找回密码均未实现（`README.md` 已注明留待后续）。
8. **文档落后于代码**：`README.md`、`docs/*.md`、《项目原理文档》都**没有官网、OCR、政策监测**这三块；`README.md` 第 81 行仍写"pytest 53 项"（实际 113）。

## 6. 下一步（按优先级）

1. **止血安全与数据**：换 root 口令 + 改密钥登录；给 `/opt/tax-data/app.db` 配每日 3:00 备份并**验证能恢复**（只备份不验证等于没备份）。
2. **解除 502 根因**：备案通过后把 `api.fruitscope.cn` A 记录指向 `47.95.158.86`，`certbot --nginx -d api.fruitscope.cn` 签证书，再把 `vercel.json` 与 `frontend/vercel.json` 的 destination 换成 `https://api.fruitscope.cn/api/:path*`，去掉绕行。
3. **补文档缺口**：`README.md` 补官网章节并把测试数改 113；`docs/技术全景.md` 补 OCR 与政策监测两条链路；《项目原理文档》下一版加官网信息架构与 OCR 解析口径。
4. **补齐 5 张政策截图**，让首页轮播与政策长廊数据一致（`policyMedia.ts` 与 `policies.ts` 对账）。
5. **修 PCI 效度**：加术语抽象度指标（而非调权重），重跑 `scripts/validate_pci.py`，把新数值同步进 `README.md` 与 `docs/模型评估.md`。
6. **官网收尾**：`?view=portal` 之外的深链分享（首页锚点）；政策卡片移动端横滑的惯性手感；官网文案与真实功能逐条对账（避免"承诺了没做的功能"）。

## 7. 关键文件清单

| 文件路径 | 作用 | 是否可改 | 注意事项 |
|---|---|---|---|
| `README.md` | 对外总说明、定位、模型结论 | 可改 | **数字过时**：写"pytest 53 项"（实际 113），且**完全没有官网章节** |
| `DEPLOY.md` | 部署手册 | 可改 | 前半是通用模板（路径 `/srv`），**第四节才是真实部署**（`/opt`）；第七节是政策监测 timer |
| `HANDOFF.md` | 本交接卡 | 可改 | 交接完成后由接手人更新 |
| `backend/app/core/config.py` | 配置中心（端口/CORS/LLM/SMS/OCR/PNA） | 可改 | 环境变量名必须保留 `AliasChoices` 双名兼容；`app_version` 目前 `0.2.0` |
| `backend/app/core/db.py` | 建表 + 手写轻量迁移 `_migrate_lightweight()` | **谨慎** | 不是 Alembic。新增字段必须同步加 DDL，否则线上 500 |
| `backend/app/core/ocr.py` | 百度 OCR 客户端 | 可改 | 密钥在 `backend/.env`；**没有 mock 驱动**（已刻意删除），`none` 按未开通处理 |
| `backend/engine/*.py` | 全部数值计算 | 可改，但**必须回归** | 改任何口径都要跑 `pytest -q`（113 项） |
| `backend/engine/credit_impact.py` | 修复档位→可退税额的换算 | 可改 | 档位表已改由 `rules/credit_rules.json` 驱动，别再写死 |
| `backend/agents/tax_qa.py` / `tax_calc.py` | LLM 问答与解释 | 可改 | **不得让模型参与数值**；改调用要保留 timeout / retries |
| `backend/rules/*.json` | 政策规则库 | **谨慎** | 每条须带文号 + 生效日；改完核对 `meta` 版本与 `GET /rules/summary` |
| `frontend/src/App.tsx` | 页面路由、门禁、官网入口分流 | 可改 | 新增页面必须同时改 `data/nav.ts` 的 `PageKey` + `VALID_PAGES` + `NAV_GROUPS` 三处 |
| `frontend/src/types.ts` | 类型与 `emptyProfile()` | 可改 | **`emptyProfile()` 必须全空**，禁止重新塞示例数据 |
| `frontend/src/styles.css` | 主应用样式与设计令牌 | **谨慎** | 媒体查询块**必须放文件末尾**，否则被基础样式反向覆盖（踩过） |
| `frontend/src/motion/motion.css` | 全局动效类（`.hscroll` 等） | **谨慎** | `.hscroll` **绝不能**写 `scroll-snap-type: x mandatory` 或 `scroll-behavior: smooth` |
| `frontend/src/portal/portal.css` | 官网全部样式（含背景纹样与大图） | **谨慎** | 底色只能挂 `.portal-band`；`--p-seam-h` 不要拉长；`@media` 块留在末尾 |
| `frontend/src/portal/decor/TaxArt.tsx` | 背景大图（折线图/账页/阶梯） | 可改 | 颜色只走 `--d-*` 变量；渐变 id 必须 `useId()` |
| `frontend/src/portal/PortalPage.tsx` | 官网装配 + Lenis/ScrollTrigger | 可改 | 新增动效要在 `pageRef` 的 `gsap.context` 里注册，否则卸载不回收 |
| `vercel.json` / `frontend/vercel.json` | 反代目标与 SPA 回退 | **谨慎** | 两份内容需保持一致；IP 硬编码，备案后要换 |
| `build/build_doc.py` + `build/sec_*.py` | 文档装配与章节 | 可改 | 依赖本机 LibreOffice；公式编号按"章-序"自动分配 |
| `backend/tests/` | 引擎/模型/管道/OCR/监测回归 | 可改 | 新增计算口径必须补测试，别只改代码 |

## 8. 规则与约束

- **代码 / 写作风格**
  - Python 用 `from __future__ import annotations` + 类型注解；纯函数放 `engine/`，不 import FastAPI。
  - 注释写"为什么"，不写"是什么"；中文注释。
  - 前端不硬编码颜色，一律用令牌（主应用 `styles.css` 的 `:root`，官网 `portal.css` 的 `--p-*` / `--d-*`）。
  - 文档用中文，公式走 LaTeX → OMML，不贴图片公式。

- **禁止事项**
  1. **禁止让模型做算术**：数值只能来自 `backend/engine/`，LLM 仅解释。
  2. **禁止碰真实涉税数据**：不接电子税务局、不申请乐企直连。
  3. **禁止造数据**：新用户不得出现任何示例/虚构档案；业务页有 `ProfileGate` 门禁。"示例"只允许存在于登录页演示弹窗（标注演示示例、不写档案）与 `backend/tests/fixtures/`。
  4. **禁止提交 `backend/.env`**、禁止把密钥写进代码或提交信息（含百度 OCR 密钥）。
  5. **禁止在 Vercel 配 Python 函数**：该路径历史上始终 404，已放弃。
  6. **禁止 `rm -rf` / `git clean -fdx`**：会带走 `backend/data/app.db`、`papers/pdf/`、`frontend/public/screenshots/`。

- **依赖与环境**
  - Python **3.12**（`.python-version` / `runtime.txt`）；服务器实为 3.14.4（DEPLOY 第四节记载）。
  - 项目内**没有 venv**；本机跑后端测试用 `D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe`。
  - 后端依赖：`backend/requirements.txt`（含 `sqlalchemy>=2.0`、`pydantic-ai-slim[openai]`）。
  - 根目录 `requirements.txt`：给 Railway 用，**与 backend 那份不同**，不要互相覆盖。
  - 前端：React 19 / TS 5.8 / Vite 7，`npm ci` 走 `package-lock.json`；动效依赖 `gsap` + `lenis` + `lucide-react`。

- **必须遵守的规则**
  - 业务规则口径：住房租金必须**显式勾选** `has_housing_rent`，不得"没房贷=在租房"（曾导致空档案算出 18000 元）。
  - 提交前 `pytest -q` 必须全绿（**当前 113 passed**）。
  - 改 `frontend/src` 后 `npm run build` 必须过（含 `tsc -b`）。
  - 线上更新只走 `git push origin main`（Vercel 自动构建前端）+ 服务器 `/opt/deploy.sh`（后端），不要手工改服务器文件。

## 9. 常用命令与验证方式

```bash
# ---------- 本地：后端 ----------
cd backend && D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# ---------- 本地：前端 ----------
cd frontend && npm ci && npm run dev        # http://127.0.0.1:5173
# 官网：http://127.0.0.1:5173/?view=portal

# ---------- 测试（后端 113 项）----------
D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -m pytest -q

# ---------- 前端构建（官网是独立分包）----------
cd frontend && npm run build                # 产物 dist；PortalPage-*.{css,js} 是官网分包
npx vite preview --port 4180 --strictPort   # 本地起产物预览

# ---------- 政策变更检测 ----------
cd backend && python ../scripts/policy_watch.py --check     # 只看差异，不动基线
python ../scripts/policy_watch.py --confirm                 # 人工核对后更新基线

# ---------- 健康检查 ----------
curl http://127.0.0.1:8000/api/v1/health
curl "http://47.95.158.86/api/v1/health"
curl "http://47.95.158.86/api/v1/llm/health?force=true"     # 真实探测 DeepSeek /models

# ---------- 线上验证链路 ----------
curl -I https://www.fruitscope.cn/                          # 前端 200
curl -s https://www.fruitscope.cn/api/v1/health             # 经 Vercel 反代到后端
# 前端是否真的换了版本：比对分包字节，别只看首页 hash（首页 hash 不会因官网改动而变）
curl -s -o /tmp/pp.css https://www.fruitscope.cn/assets/PortalPage-<hash>.css
sha256sum /tmp/pp.css frontend/dist/assets/PortalPage-<hash>.css   # 两者必须一致

# ---------- 服务器运维 ----------
ssh root@47.95.158.86
systemctl status tax-api --no-pager && journalctl -u tax-api -f
systemctl list-timers tax-policy-watch.timer
nginx -t && systemctl reload nginx
/opt/deploy.sh
cp /opt/tax-data/app.db /opt/tax-data/backup/app-$(date +%F).db
```

## 10. 已知问题与坑

1. **两个 git remote**：`origin` → `github.com/qing1989620/balance-tool.git`（**用户已明确：只推这个**），`game` → `game-1.git` 是历史遗留，`DEPLOY.md` 前半模板里的 `game-1.git` 是过时写法，别照抄。**服务器实际拉哪个 → 待确认**。
2. **两份 `requirements.txt`**：根目录（Railway）与 `backend/`（生产）内容不同。历史上漏 `sqlalchemy` 导致全新机器启动即崩。
3. **`.env` 必须在 `backend/.env` 且属主 `www-data`**：`main.py` 用 `Path(__file__).parents[1]/".env"` 定位；权限若是 `600 root`，systemd 下 `www-data` 读不到，报 `PermissionError`。
4. **Vercel 502 不是后端挂了**：`ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR` 是东京边缘 → 北京源站的跨境抖动，nginx 日志同一分钟常为 200。已加中文提示 + 自动重试，根因只能靠备案后直连解决。
5. **备案未完成时不能用域名直连后端**：浏览器直接访问 `http://47.95.158.86` 会被拦，前端只能经 Vercel 同源反代。
6. **clone 下来会"缺文件"**：`docs/*.pdf`、`papers/pdf/`、`scripts/_raw/`、`papers/analysis/*.json`、`backend/data/policy_watch_state.json` 都在 `.gitignore` 里，**不是丢失，是刻意不入库**。
7. **`styles.css` 媒体查询位置**：720px 块若写在基础样式之前会被反向覆盖，移动端直接失效。留在文件末尾。
8. **SQLite 迁移是手写的**：`_migrate_lightweight()` 只有 `PRAGMA table_info` + `ALTER TABLE`，没有版本表。加字段忘改这里 → 线上 500，且只在旧库复现。
9. **前端 `VITE_API_BASE_URL` 现在应当留空**：走同源反代。一旦在 Vercel 配了它，请求会绕过反代直连后端，可能触发 CORS / 混合内容拦截。
10. **本地 `.env` 的 CORS 白名单只有 localhost**：没有 `fruitscope.cn`，这是对的（生产同源代理），别以为漏配。
11. **官网 `.hscroll` 不能加 `scroll-snap-type` / `scroll-behavior: smooth`**：前者让每次滚轮（100px）小于半张卡而被吸附回原位，表现为"怎么滑都纹丝不动"；后者让直接赋值 `scrollLeft` 变成动画、连续滚轮互相打断。横向"滑不动"先查 `motion.css` 的 `.hscroll`。
12. **官网底色只能挂 `.portal-band`**：`.portal-section` 是 `max-width:1080px` 的居中栏，底色写上去宽屏下两侧就是硬切。验宽屏必须用 1440 / 1920 两个宽度。
13. **深浅过渡带 `--p-seam-h` 只能占一屏一小截**（现 `clamp(34px, 3vw, 50px)`，窄屏 30px）：拉长会显空；**压到 40px 以下必须把色阶从 8 级加密到 16 级**，否则显出等高线。
14. **背景大图（`decor/`）只能挂 `.portal-band`**：放 `.portal-section` 里会被 1080 内容栏裁成"中间一块线稿"。浅色区要把图压在**标题右侧那片空白**（放右下角会被纸白卡片整排盖死）；窄屏改"区块底部通铺图带"，能露多高由 `padding-bottom` 决定。
15. **章节编号在标题左侧页边**（`right: calc(100%+14px)`，≥1280px）：放右侧会被背景大图横线穿过。`.portal-boundary` 若写回 `overflow: hidden` 会把编号剪没。
16. **官网自动截图验证两个坑**：① 这个页面 `window.scrollTo / scrollBy` **不生效**，只有 `scrollIntoView` 能动；② `.portal-reveal` 有 3 秒兜底，截图前至少等 3.5 秒，否则拍到白页。Edge headless `--screenshot` 输出必须给绝对路径（否则报拒绝访问 0x5）。

## 11. 新账号接手注意事项

- **先读哪些文件（按顺序）**
  1. `README.md` —— 全貌、定位、三个模型的结论与"不能破的边界"（注意其数字与官网章节已过时）。
  2. `DEPLOY.md` **第四、七节** —— 真实拓扑（`/opt` 路径、systemd、nginx、反代）与政策监测 timer。前三节是通用模板。
  3. `backend/app/core/config.py` —— 全部环境变量与默认值，比文档准。
  4. `backend/engine/models.py` + `backend/app/schemas/requests.py` —— 数据结构，改接口前必看。
  5. `frontend/src/App.tsx` + `frontend/src/data/nav.ts` —— 页面清单、导航分组、建档门禁、官网入口分流。
  6. `frontend/src/portal/portal.css` 顶部变量区 —— 官网的配色/过渡/纹样全部集中在那里。
  7. `docs/技术全景.md`、`docs/模型评估.md` —— 自评与已知短板（含负面结果）。

- **不要先做什么**
  - 不要跑 `git clean` / `git checkout -- .`：会带走未入库的 DB、PDF、截图。
  - 不要删 `backend/data/` 下任何东西；不要在没有备份时对 `/opt/tax-data/app.db` 执行迁移。
  - 不要把 `.env` 覆盖成 `.env.example`（会清空 `DEEPSEEK_API_KEY` 与百度 OCR 密钥）。
  - 不要在 Vercel 上尝试 Python 函数。
  - 不要为了"好看"给新用户预填任何示例数据 —— 上一轮就是因此返工。
  - 不要用 `git push game main`（那个 remote 已废弃）。

- **有疑问先问什么**
  1. 服务器 `/opt/tax-credit-agent` 的 git remote 到底指向哪个仓库（`balance-tool` 还是 `game-1`）？这决定 push 到哪里才算生效。
  2. 域名备案进度如何？决定 502 是继续忍还是马上根治。
  3. 这个项目的验收场景与截止时间（课程 / 大创 / 参赛）？决定优先级是先补文档还是先补功能。
  4. `47.95.158.86` 的 root 口令是否已更换？未换之前不要在共享环境里贴任何服务器输出。

## 12. 待确认问题

- [ ] 服务器 `/opt/tax-credit-agent` 的 git remote 指向（`balance-tool.git` 还是 `game-1.git`）—— 本地已确定只推 `origin`（balance-tool），服务器侧仍未核实。
- [ ] `/opt/deploy.sh` 的实际内容与执行身份（DEPLOY.md 只记了路径，未记内容）。
- [ ] 阿里云安全组入方向 443 是否已放行（DEPLOY.md 待办写"80/443 当前 80 不通"，但线上 80 已通，状态可能已变）。
- [ ] `backend/data/app.db`（本地）里是否已有真实用户数据，还是只有开发期账号。
- [ ] `TAX_AGENT_MODEL` 生产用的是 `deepseek-flash` 还是 `deepseek-v4-pro`（本地为 `flash`）。
- [ ] 5 位 LLM 评分者的 prompt 与温度是否固定（影响 PCI 效度可复现性），见 `scripts/llm_rate_policies.py`。
- [ ] 项目性质与验收标准（课程作业 / 大创 / 竞赛）及截止时间，仓库内无记录。
- [ ] 百度 OCR 免费额度（1000 次/月）何时耗尽、超额后是否切 `http` 驱动。
