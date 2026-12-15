# 项目交接卡

> 生成方式：只读扫描工作区（目录结构 / README / 配置 / 代码 / git）+ 实跑回归与构建，未修改任何业务文件。
> 扫描时点：**2026-12-15 21:55** · 分支 `main` · 最新功能提交 `9d86d8b`（`style(ocr): 上传面板标题去重`）· 本地 / GitHub / 服务器三处 HEAD 一致（服务器 `/opt/tax-credit-agent` 有 3 个 `.env.bak-*` 未跟踪备份，不影响代码）
> 实测数据：`pytest -q` **227 passed**（12.64s）· `app.openapi()` **89 路径 / 97 操作** · `npm run build` 通过（`tsc -b` + vite）
> 工作区：仓库内有 3 个**未入库**的项目书配图目录（`docs/.slidep/`、`docs/ppt-assets/`、`docs/项目书配图/`），是手工 PPT 产物，不是运行依赖。
> 原则：事实优先；无法从仓库内证实的一律标注 **待确认**。
>
> **本版相对上一版（`b680d0e` 时点）的实质变化**：这一轮从"登录认证可用"推进到"正式上线 + 防刷 + 可观测"，代码集中在 `auth.py`、`captcha.py`、`usage.py`、`admin.py`、`Login.tsx`、`Admin.tsx`、nginx 配置与官网页脚。
> ① **登录 / 注册 / 找回密码拆成三个独立分区**（`f3dc6d5`），注册单独要求用户名 + 邮箱 + 邮箱码。
> ② **域名 + 正式 HTTPS**（`bdb1839`）：`arllm.cn` / `www.arllm.cn` 切 Let's Encrypt，80 → 301 到 443；ICP 展示号补全为 `湘ICP备2026061320号-1`（`546421a`）。
> ③ **注册防刷**（`2a24e9c`）：图形验证码 + 一次性消费 + IP 限频 + 拒绝 `+` 子地址；测试会从 SVG 读回明文锁定前后端契约。
> ④ **管理后台 API 用量看板**（`7afd4af`）：LLM 调用 / tokens / 成本估算 / 真实提问，邮件与短信调用次数。
> ⑤ **项目书配图 PPT**：按申请书 4 个图位做了 4 页示意图，产物未入库（见工作区说明）。
> ⑥ **政策问答积分制**（`1fc2dae`、`8da7045`、`4f86ea7`、`c1b45da`）：每日 150 积分改为**手动领取**、7 天过期，150 分 ≈ ¥0.30 模型成本；问答按实际 tokens 成本扣分；后台用户详情可加分/扣分并看流水；前端个人工作台与问答侧栏有积分卡片和领取按钮。
> ⑦ **上传面板重做**（`4f86ea7`、`9d86d8b`）：`OcrImport` 从灰底原生上传控件改为与前端一致的虚线 dropzone + 胶囊「选择图片」按钮，支持点击/拖拽，移动端按钮整行。
> 详见 §4 第 29—35 条、§10 第 36—42 条。

## 1. 项目一句话目标

把中国财税政策从"看不懂的文件"变成"可计算、可推演、可复核的决策"：

- **B 端（企业 / 代账机构）**：官方系统告诉你"现在几级、能退多少"，本工具告诉你"**先补缴还是先申请，哪条路净现金流最大**"。
- **C 端（个人纳税人）**：个税 App 告诉你"能扣多少"，本工具告诉你"**漏了哪几项、什么时候必须办、办错损失多少**"。

平台名：**税无遗策**（政策适配与利益推演）。硬约束是"模型只解释、引擎才算数"。

## 2. 当前阶段

**开发完成 + 已上线试运行（灰度），尚未验收。当前主入口已切到域名 + 正式 HTTPS。**

- 功能闭环：官网 → 注册/邮箱验证登录 → 建档 → 信用体检 / 退税测算 / 联合决策 / 家庭联合优化 / 审计证据链 / 政策问答 / 个人工作台，前后端已打通。
- **线上主入口**：`https://arllm.cn`（`www.arllm.cn` 同站；nginx 80 → 301 到 443，托管前端 + 同源反代 `/api/`）。`https://www.fruitscope.cn`（Vercel）是备用入口，两处指向同一后端。ICP：`湘ICP备2026061320号-1`。Let's Encrypt 证书由 certbot 自动续期。
- 上一版交接卡（`b680d0e` 时点）之后又落了多轮；本轮最新是 `3f08129`（功能提交 `9d86d8b`），期间的关键提交：
  - **登录分区（`f3dc6d5`）**：`pages/Login.tsx` 把登录 / 注册 / 找回密码拆成三个独立 Tab，注册表单要求用户名 + 邮箱 + 邮箱验证码。
  - **API 用量看板（`7afd4af`）**：`core/usage.py` + `UsageLog` 表 + `GET /admin/usage` + `Admin.tsx` 的「API 用量」卡片与最近调用表，记录 LLM 调用 / tokens / 成本估算 / 真实提问与邮件短信次数。
  - **ICP 页脚（`40de056`）**：官网页脚挂 `湘ICP备2026061320号`；`546421a` 补全为带网站序号的 `湘ICP备2026061320号-1`。
  - **域名 + 正式 HTTPS（`bdb1839`）**：`deploy/nginx-tax-credit.conf` 切到 `arllm.cn www.arllm.cn`，80 → 301 到 443；certbot 签发 Let's Encrypt 证书并自动续期。
  - **注册防刷（`2a24e9c`、`8af66cf`、`5da04cb`）**：`core/captcha.py` + `CaptchaCode` 表；注册和注册发码都必须带 `captcha_id + captcha_code`；按 IP 当日限频；拒绝 `+` 子地址；阈值写进 `.env.example`。
  - **项目书配图**：按申请书 4 个图位做了 4 页 PPT 示意图（总体链路 / 三模块关系 / 技术路线 / 平台界面），文件在 `docs/项目书配图/`，未入库。
  - **问答积分（`1fc2dae`、`8da7045`、`c1b45da`、`4f86ea7`）**：`core/points.py` + `PointGrant` / `PointTransaction`；每日 150 分改为**手动领取**、7 天过期、按成本 500 分/元扣分；`/qa/points`、`POST /qa/points/claim`、`/admin/users/{id}/points`、后台详情积分管理；前端 `PointsCard` 在个人工作台与问答侧栏显示余额并提供领取按钮。顺带修了 `pydantic-ai` 新版 `input_tokens/output_tokens` 字段未读取导致 LLM 用量恒为 0 的问题。
  - **上传面板重做（`4f86ea7`、`9d86d8b`）**：`OcrImport` 去掉灰底原生上传控件，改为虚线 dropzone + 胶囊「选择图片」按钮，支持点击/拖拽，移动端按钮整行；标题去重为「扫描录入 → 上传图片」。
- 未完成项转为**公安联网备案**（数据码有效期至 2027-01-10，网站联通 30 日内）、**运维**（root 口令未换、数据库无备份）、**产品闭环**（报表页未消费 `trace_steps`）、**学术效度**（PCI v2 与旧 PCI 相关 0.509 未达自定门槛）、**仓库卫生**（项目书配图 PPT 未入库），不阻塞演示，阻塞"正式上线"。
- **接手人注意**：`3f08129` 之后目前没有未提交代码改动；本地、GitHub、服务器代码 HEAD 一致。服务器 `/opt/tax-credit-agent` 下有 3 个 `.env.bak-*` 未跟踪备份（含敏感配置，别提交、别贴出来）。§4 的代码条目全部有效。

## 3. 工作区与关键目录

- **工作区根目录**：`tax-credit-agent/`（绝对路径 `D:/qing_zhuomian_/草稿区/1/tax-credit-agent`；上一级 `草稿区/1/` 只放选题、立项方案、两份原始 docx 与本机验证脚本，不属于代码库）
- **关键目录及作用**：

| 目录 | 作用 |
|---|---|
| `backend/app/` | FastAPI 装配、路由（`api/v1/`）、配置（`core/`）、ORM 模型（`models/`）、请求体（`schemas/`） |
| `backend/engine/` | **确定性计算引擎**，24 个 `.py`（22 个业务模块 + `__init__` + `rules/` 子包）。所有数值只在这里产生 |
| `backend/engine/rules/` | **规则编译器**：`compiler.py`（AST 白名单校验 + 生效区间 + SHA-256 校验和），把 `rules/*.json` 变成可执行表达式 |
| `backend/runtime/` | 运行时服务（非纯函数）：`audit.py`（可审计证据链）、`trace.py`、`tasks.py`、`permissions.py`、`registry.py` |
| `backend/agents/` | LLM 层（2 个 Agent：`tax_calc`、`tax_qa`），只做意图理解与解释 |
| `backend/rules/` | 政策规则库 JSON（`credit` / `refund` / `individual` / `employer` / `materials` 五份，带文号与时效） |
| `backend/data/` | SQLite（`app.db`）、政策语料（`policies_corpus/` 29 个文件）、结构化结果（`structured/`）、分析报告、`pci_v2.json`、`rule_baseline.json`、`rule_diff.json`、`audit_chain.jsonl` |
| `backend/pipelines/` | 采集清洗链路（中文数字归一化、条款切分、要素抽取） |
| `backend/tests/` | **24 个 `.py`（23 个测试模块 + `__init__` + `fixtures/`）、220 项全部通过**（本次实测 11.80s） |
| `frontend/src/pages/` | **17 个 `.tsx`**（`PageKey` 同数量）；无 react-router，走 `?page=` 查询参数 |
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

1. **双引擎架构落地**：`backend/engine/`（24 个 `.py`）+ `backend/runtime/` + `backend/agents/`（仅 2 个 Agent），共 **85 个路径 / 93 个接口**（实测 `app.openapi()`）注册在 `backend/app/api/v1/router.py`。
2. **用户系统**：注册 / 登录 / 登出 / 会话 + **手机号验证码登录** + **邮箱验证四场景**（注册验证、验证码登录、登录后绑定/更换、找回密码）。**注册必须用户名 + 邮箱一起**；账号密码登录的 `username` 字段带 `@` 时按邮箱找，否则按用户名找。scrypt 加盐、32 字节 token、14 天过期、按 `user_id` 强制隔离。邮箱验证码只存 scrypt 哈希，5 分钟过期、一次一用、同邮箱 60 秒重发间隔/每日 10 条/单码最多试 5 次；重置密码会撤销该账号全部旧会话。短信驱动支持 `none / mock / http / aliyun / pnvs`；**生产当前 `SMS_PROVIDER=none`，手机号登录关闭**（pnvs 驱动与 AccessKey 保留在服务器 `.env`，随时可切回）。见 `backend/app/core/security.py`、`core/mailer.py`、`core/sms.py`、`models/user.py`、`api/v1/auth.py`。
3. **B 端三件套**：信用体检（起评分 + 扣分 + 不可评 A 阻断）、留抵退税测算（五项资格 + 行业分档 + 计算轨迹）、三路径联合决策（不修复 / 即时补缴 / 守信加分后）。**修复档位已改为规则库驱动**（`credit_impact.py` + `rules/credit_rules.json`），补齐 40% 档展示。
4. **C 端能力**：七项专项附加扣除体检、年度汇算试算、年终奖两种计税对比、个人养老金、灵活就业参保、重点群体优惠。见 `engine/individual.py`、`pages/CPortal.tsx`。
5. **六个可计算模型**（前三个回答"做什么"，后三个回答"怎么做最划算"，分工表见文档表 6-1）：
   - M1 方法论 · 政策复杂度指数 **PCI v2**（Bradley–Terry 成对比较，5 位评分者 × 29 份语料，bootstrap 200 次，固定 logistic 0–100 映射）。见 `engine/pci_v2.py`、`scripts/validate_pci_v2.py`、数据 `backend/data/pci_v2.json`。
   - M2 方法论 · 信用时点决策（有限期状态枚举求最优停时）。见 `engine/credit_plan.py`。
   - M3 方法论 · 触达漏斗**分层贝叶斯版**（Beta 先验 + log-normal kappa 超先验，层间只汇聚精度不汇聚均值，蒙特卡洛输出 P10/P50/P90 + 先验敏感性 + 先验预测覆盖率）。见 `engine/policy_funnel_bayes.py`。旧版 `policy_funnel.py` 仍在（作对照）。
   - M4 决策 · **修复规划**（预算约束下的组合优化，精确分支枚举 ≤4^6=4096，不引入 OR-Tools）。见 `engine/repair_planner.py`，详见 §4 第 8 条。
   - M5 决策 · **DRO 鲁棒决策**（期望 / CVaR 最坏 5% 尾部 / 最小最大后悔三目标）。见 `engine/decision_robust.py`。
   - M6 决策 · **家庭联合扣除优化**（扣除归属 + 年终奖单独/并入 + 养老金归属，精确枚举 ≤3^4）。见 `engine/household.py`，详见 §4 第 10 条。
6. **规则工程层（新增）**：
   - **规则编译器** `engine/rules/compiler.py`：AST 白名单（禁函数调用/属性访问/下标/推导式/lambda，防规则 JSON 变 RCE 入口）→ 生效区间 + SHA-256 校验和 → 可执行表达式。四份规则集版本 `credit 2026.11.1` / `refund 2026.11.1` / `individual 2026.12.1` / `employer 2026.12.1`。
   - **规则基线 diff** `scripts/rule_diff.py` + `backend/data/rule_baseline.json`：当前与基线**一致**（`changed: []`）。脚本只报差异，不自动改规则、不自动跑测试。
   - **规则库审计** `engine/rule_audit.py`：29 份语料中规则型 19 份、叙事型 10 份、**已建模 8 份（覆盖率 42.1%）**；量化要素 693 项中已建模 80 项（11.5%）。
7. **税务事件滚动时间窗** `engine/time_window.py`：36 个月回溯 + 2019-04-01 即征即退分界；给定事件账本与申请日算"窗口内有没有/有几条"，无事件日期时回退旧字段并在 `assumptions` 说明。**刻意不做**"连续 3 个月"（需要月度状态账本，不是单条事件能表达）。
8. **通用信用修复规划器** `engine/repair_planner.py`：把 D01–D06 每个扣分项拆成可选修复动作，预算约束下精确分支枚举（≤4^6=4096 状态，不引入 OR-Tools）求净现金流最大。**不发明成本**：非 D03 项必须由调用方传 `costs`，否则按 0 计并明确提示会高估；40% 档需人工认定，不自动选。
9. **可审计证据链** `backend/runtime/audit.py` + `app/api/v1/audit.py`：五接口 `GET /audit/rules`、`GET /audit/status`、`GET /audit/chain`、`POST /audit/verify`、`POST /audit/export`。canonical JSON + SHA-256 前序哈希链，**只存 input_hash / output_hash / 规则版本 / span / 引用，不存原始涉税数据**；PROV 导出是 W3C PROV-JSON 风格结构（不是电子签名，需不可否认要接 Sigstore / 可信时间戳）。前端页 `pages/AuditChain.tsx`（带 PROV 文件下载）。
10. **家庭联合优化（C 端）** `engine/household.py` + `me.py`：`GET/PUT /me/household`、`POST /me/household/optimize`，`HouseholdProfile` 表持久化（`user_id` 主键 + `payload` Text）。最多 2 名成员、精确枚举 ≤3^4 组合，做扣除归属 + 年终奖单独/并入 + 养老金归属；**不做收入转移、不改工资发放方式**。前端页 `pages/Household.tsx`。
11. **逐数字条款映射（Phase 4B）**：`engine/models.py` 新增 `TraceStep(label / value / formula / clause / rule_version / engine_function)`，`RefundResult.trace_steps`；`engine/refund.py` 的资格校验、可退基数、可退税额全部写入 `trace_steps`。`agents/tax_calc.py` 返回值新增 `"audit"` 键。
12. **政策内容四件套**：政策长廊（12 条，`PolicyGallery.tsx`）、政策时间线（90 天内到期高亮，`PolicyTimeline.tsx`）、政策图谱（三层连线，`PolicyGraph.tsx`）、备查材料清单（`engine/materials.py`，并入综合报告 `Report.tsx`）。
13. **扫描录入（真实 OCR）**：接百度智能云实识别（`ocr_provider=baidu`），接口**必须登录**、每用户每日 30 次、单图 4 MB 上限；识别文本经 `engine/ocr_parse.py` 抽字段回填。见 `app/api/v1/ocr.py`、`core/ocr.py`、`components/OcrImport.tsx`。
14. **政策原文每日变更检测**：`scripts/policy_watch.py` 生成语料指纹，线上由 systemd `tax-policy-watch.timer` 每天 07:30 跑，状态写 `backend/data/policy_watch_state.json`。**只报警，不改规则库**——更新基线是人工动作（`--confirm`）。见 `DEPLOY.md` 第七节。
15. **对外官网（`frontend/src/portal/`）**：6 章（首页 / 平台能力 / 产品实况 / 推演旅程 / 政策底座 / 平台边界）+ 顶部导航 + 右侧章节导轨 + 页脚。匿名访客落根路径先看官网，`?view=portal` 任何时候可看。Lenis 平滑滚动 + GSAP ScrollTrigger，21 项动效清单。
16. **官网视觉五轮返工**：① 政务蓝金主题（衬线标题用 Noto Serif SC 子集 `portal-serif-sc.woff2`，22KB；真实截图卡；页脚只留邮箱）；② 深浅区块接缝 43px 短过渡带（oklab + 16 级色阶）；③ 背景纹样 + 推演旅程改仪表面板（`JourneyPipeline`）+ **税务主题背景大图**（`decor/TaxArt.tsx`）+ 章节大号描边编号；④ 手机端背景改"区块底部通铺图带"；⑤ **手机端动效全面修复**（见 §10 第 17 条）。
17. **侧边栏重构**：抽成 `components/Sidebar.tsx` + `data/nav.ts`，图标换语义图标（lucide），补 `aria-current`、`:focus-visible` 焦点环、44/48px 触屏目标、`dialog` 语义抽屉。
18. **《项目原理文档》v1.3**（`d0a93bc`）：**126 页、129 个编号公式、19 章 + 4 附录、592 个 OMML 公式块全部正确渲染**。相对 v1.2 的变化：
    - **新增第 10 章「B 端决策：修复、预算与不确定性」**：组合优化（精确枚举 ≤4^6）、预算约束的阶跃形状、DRO 三目标、滚动时间窗事件代数。写进了那组反直觉实测：只修 D01+D02（零成本）→ 78 分 B 级 → 可退 1000 万；补 D03 花 50 万 → 仍是 1000 万。并明确界面必须同时说「补缴不增加退税额」和「社保是法定义务」。
    - **新增第 11 章「可审计性：让每个数字都能被复核」**：逐数字条款映射（7 步 `TraceStep` 链路）、规则版本 + checksum、前序哈希链篡改检测、PROV 导出。并**如实写了"不可否认未实现"**。
    - **第 6 章由"三个可计算模型"扩为"可计算模型"**（M1–M6 分工表），新增 6.2.8 PCI v2（BT，与旧 PCI 相关 0.509、与嵌套深度仅 0.186）、6.4.7—6.4.10 M3 分层贝叶斯、6.5 M6 家庭联合。
    - **重编号 16—18 章 → 17—19 章**，`EQ_NAMES`、`chapter_titles`、全部交叉引用同步；15.1 测试分布由 72 项重写为 205 项（21 个文件逐项列出）；18.0.1 新增 v1.3 六条缺口；18.1 由三个负面结果扩为四个。
    - **7.1 补写 M4—M6 与经济学曲线的定位关系**（M4 是 7.7 复杂度外部性在企业侧的镜像、M5 是 7.3 遵从曲线的不确定性版本、M6 是 7.2 拉弗曲线在家庭内部的重新分配）。
19. **部署落地（历史起点，后续被第 20、31 条取代）**：Vercel 静态前端 + 阿里云 ECS 后端（`/opt/tax-credit-agent`、systemd `tax-api.service`、nginx `:80` 反代 `/api/`），Vercel `rewrites` 把 `/api/*` 反代到 IP。见 `vercel.json`、`DEPLOY.md` 第四节。官网是 Vercel 按 `main` 自动构建，服务器**不托管前端**。服务器直连 GitHub 失败时走 `_push_bundle.py`（本机脚本，仓库外）。

20. **IP 直连上线（`75e41f0`，已被第 31 条取代）**：`http://47.95.158.86` 曾直接访问完整平台。nginx 两站点并存——`tax-api`（`default_server`、`server_name _`，只反代 `/api/`）与 `tax-credit`（`server_name 47.95.158.86` 精确匹配 IP，`root /var/www/tax-credit`、`try_files $uri $uri/ /index.html` 回落前端路由、`/assets/` 长缓存、`index.html` no-cache、`/api/` 反代 `127.0.0.1:8000`）。前端 `VITE_API_BASE_URL` 留空走同源相对路径，因此无跨域。部署脚本 `deploy/_deploy_ip.py`（备份旧配置 → 递归上传 dist → 启用 → `nginx -t` → reload → 自检），幂等可重跑。
21. **政策问答升级为三栏对话工作台**：左「会话列表」— 中「消息流」— 右「笔记本」。回答卡含结论、按文号合并后折叠的依据、折叠的适用条件、置信度徽标、复制、存笔记；等待分三段文案（检索规则库 → 整理依据 → 生成结论），因为 `qa/ask` 实测约 10 秒。小屏 <1180px 左右两栏变抽屉。
22. **问答会话与笔记落库（`75e41f0`）**：`qa_sessions` / `qa_messages` / `qa_notes` 三表（`backend/app/models/qa.py`），`answer_json` 原样存结构化答案以还原完整回答卡；`qa.py` 八个接口（会话列表/新建/详情/删除、追加消息、笔记列表/新增/删除）。隔离靠 `CurrentUser` + 归属校验，别人的会话返回 **404 而非 403**（避免用状态码探测）。删会话时**显式级联删**消息与笔记——SQLite 默认不启用外键。首条用户消息自动把会话标题改成问题前 18 字。前端 `PolicyQA.tsx` 不再读写 localStorage。
23. **政策图谱重写**：从"卡片中心发散的扇形连线"改为**三列泳道**（可享权益 / 规则库 / 政策原文），四个规则库各一个域色（青绿 176 / 砖红 20 / 靛蓝 222 / 琥珀 38），政策按真实挂靠关系排进泳道、连线水平出线不交叉。悬停高亮完整路径（政策 → 规则库 → 权益），其余淡出。**未挂靠的 21 份不进画布**，只在侧栏列出。修了一处数据误判：`edges` 里 `target` 有两种（`rule-*` 是挂靠，其余是**政策引用政策**），原实现把两类混为一谈，导致 29 份只渲染出 22 个节点。
24. **政策速览视觉升级**：新增 `POLICY BRIEF` eyebrow；卡片圆角 22px、三层阴影、顶边渐变高光条；舞台三团彩色光晕（青绿 0.72 / 砖红 0.36 / 暖黄 0.26，`blur(48px)`）+ 三色各自动画（16s / 21s / 18s 漂移）；渐隐点阵网格；侧卡景深（降透明 + 轻模糊）替代暖白纱；数字下划线；区块底部渐变分隔线。**配色教训**：暖色面积过大整区发黄显脏，必须以主色为主、暖色点缀。
25. **经济学工作台排版规整 + OCR 入口组件化**：`.grid-3 > .card` 改 flex column + `height:100%`，`.card-title` / `.seg-group` / `svg` / `.econ-big` / `p` 统一 margin 节奏，`.econ-source`（details）`margin-top:auto` 贴底，使同行卡片的"文献依据"按钮落在同一条线上（实测两行卡片高度分别 333 / 264 完全一致）。OCR 入口从一行文字链接改为独立卡片 `components/ScanEntryCard.tsx`（虚线边框 + 图标块 + 胶囊按钮 + 整卡可点 + 键盘可达）。
26. **邮箱验证四场景（`47b5495`）**：
    - **注册验证**：`POST /auth/register` 增加 `email` + `code`，后端校验通过才建号；`EMAIL_REQUIRE_FOR_REGISTER=true` 默认强制，未配置 SMTP 时发码接口 503。
    - **验证码登录**：`POST /auth/email/send?purpose=login` + `/auth/email/login`，邮箱未注册自动建号（用户名 `e` + 随机 hex，避免用邮箱前缀撞已有账号）；老账号首次用邮箱码登录会补写 `email_verified_at`。
    - **绑定/更换邮箱**：登录后 `POST /auth/email/bind/send` + `/auth/email/bind`，验证码与 `user_id` 绑定，A 账号不能用 B 账号的码；已被其他账号占用的邮箱返回 409。
    - **找回密码**：`POST /auth/email/send?purpose=reset` + `/auth/email/reset`，成功后 `UPDATE user_sessions SET revoked=1`，旧 token 立即 401。
    - **数据**：`User.email / email_verified_at`；`email_codes(email, code_hash, purpose, user_id, expires_at, used_at, attempts, ip)`；`db._migrate_lightweight()` 补两列 + `ix_users_email_unique` 部分唯一索引。SMTP 驱动在 `core/mailer.py`（none|smtp，465 SSL / 587 STARTTLS），日志只打脱敏邮箱、不打验证码。
    - **前端**：`Login.tsx` 三入口（账号密码 / 手机验证码 / 邮箱验证码）+ 注册邮箱码 + 忘记密码；`CPortal.tsx` 挂 `EmailBindCard.tsx` 做绑定/更换；`api.ts` 增 `sendEmail / emailLogin / sendBindEmail / bindEmail / resetPassword`。
    - **实测**：`pytest -q` 213 passed（当时新增 7 项邮箱回归；当前全量已到 220）；`npm run build` 通过；服务器已配 QQ SMTP，`/auth/email/send` 真实发信 200。
27. **管理后台 `/admin`（`d24fa91`）**：
    - **门禁**：`User.is_admin` + `CurrentAdmin`；普通用户 token 访问 `/admin/*` 一律 403。管理员账号由 `ADMIN_USERNAME / ADMIN_PASSWORD` 首次启动种子（`db._seed_admin()`），已存在同名账号不提权、不覆盖密码。
    - **接口**：`POST /admin/login`、`GET /admin/overview`、`GET /admin/users`（搜索/分页）、`GET /admin/users/{id}`（档案/扣除/家庭/快照/问答/审计/会话）、`POST /admin/users/{id}/active`（停用撤销会话）、`DELETE /admin/users/{id}`（清理业务数据并写管理员日志）。
    - **前端**：`pages/Admin.tsx` 独立分包（约 12KB gzip），token 存 `tca_admin_token`；`App.tsx` 在路径 `/admin` 时直接渲染，不经过普通登录态。列表脱敏联系方式，详情给完整字段。
28. **登录标识扩展（`b680d0e`）**：账号密码登录的 `username` 字段带 `@` 时按邮箱找（邮箱格式非法按"账号或密码错误"处理，不泄露字段类型）；前端登录框改「用户名或邮箱」。**HTTPS 已切正式证书**：`arllm.cn` / `www.arllm.cn` 用 Let's Encrypt，nginx 80 → 301 到 443；`deploy/nginx-tax-credit.conf` 保持域名 + 443 配置。

29. **登录 / 注册 / 找回密码分区（`f3dc6d5`）**：`pages/Login.tsx` 顶部改为三个独立 Tab，不再是"登录页里塞一个注册模式"。注册 Tab 明确要求用户名 + 显示名称（可选）+ 邮箱 + 邮箱验证码 + 密码；邮箱/短信倒计时各自独立；三个 Tab 共用同一张登录卡视觉。
30. **管理后台 API 用量看板（`7afd4af`）**：
    - `core/usage.py` + `UsageLog` 表记录外部调用：LLM 问答 / 测算的 provider、model、tokens_in/out、成本估算、duration_ms、question、answer_summary、status/error；邮件与短信调用也计入 kind=`email` / `sms`。
    - `GET /admin/usage` 汇总 by_kind 的 calls / success / fail / tokens / cost，并给最近 20 条流水；`Admin.tsx` 新增「API 用量」卡片与最近调用表。
    - **成本是估算**：按 `LLM_COST_INPUT_PER_1M=1.5`、`LLM_COST_OUTPUT_PER_1M=4.5` 人民币算，不是厂商账单；换模型时改 `.env` 即可。
31. **ICP 备案号 + 正式域名（`40de056`、`bdb1839`、`546421a`）**：官网页脚挂工信部链接；展示号从主体号补全为带网站序号的 `湘ICP备2026061320号-1`。`arllm.cn` / `www.arllm.cn` A 记录指向 `47.95.158.86`，nginx 80 → 301 到 443，443 托管前端 + 同源反代 `/api/`。**当前 IP 直接访问会落到 `tax-api` 默认站的纯文本根路径，不再托管前端**；主入口请用域名。
32. **注册防刷（`2a24e9c`、`8af66cf`、`5da04cb`）**：
    - `core/captcha.py` 生成 SVG 图形验证码（4 位，去掉易混字符），服务端只存 hash；一次性消费、3 分钟过期、最多 5 次尝试、校验请求 IP。
    - `GET /auth/captcha` 返回 `{captcha_id, image, expires_in}`；`POST /auth/register` 与 `POST /auth/email/send`（purpose=register）都要求 `captcha_id + captcha_code`，发码和注册分别按 IP 当日限额（默认 10 / 30 次）。
    - 注册邮箱拒绝 `+` 子地址（防一个邮箱无限衍生）；前端注册页展示图形码，发码/注册失败自动刷新。
    - `tests/test_email_auth.py` 会从 SVG 中读回明文验证码，锁定前后端契约；改 `CAPTCHA_LEN` / 字符集要同步改测试。
33. **项目书配图 PPT（未入库）**：按《湖南省大学生创新训练项目申请书》里的 4 个图位做了 4 页示意图（总体链路 / 三模块关系 / 技术路线 / 平台界面），放在 `docs/项目书配图/项目书配图.pptx`，素材在 `docs/ppt-assets/`，DSL 中间产物在 `docs/.slidep/`。**不是运行依赖，目前未入库**；如需交付给队友，决定是否 `git add`。
34. **政策问答积分制（`1fc2dae`、`8da7045`、`c1b45da`、`4f86ea7`）**：
    - `core/points.py`：每日 150 积分需要用户**手动领取**（`POST /qa/points/claim`，中国时区按天，同日不重复发），7 天后过期；按发放批次记账，消费时先扣最早到期批次。
    - `150 积分 = ¥0.30` 模型成本（`QA_POINTS_PER_CNY=500`）；`/qa/ask` 用 `answer_with_usage()` 取实际 tokens 成本换算积分，最低扣 1 分；降级回答不扣分；余额不足返回 402（今日未领会提示先领取）。
    - 用户端 `GET /qa/points` 返回余额、每日可领额度、是否已领、过期天数、下次过期时间；前端个人工作台与政策问答侧栏有 `PointsCard` 和「领取今日 150 积分」按钮。
    - 管理员端 `POST /admin/users/{user_id}/points` 支持正数加分、负数扣分（不能扣成负数）；`GET /admin/users/{user_id}` 带 `points`（余额、批次、最近流水），`Admin.tsx` 用户详情新增积分管理与流水。
    - **重要修复**：`pydantic-ai` 当前版本 Usage 字段是 `input_tokens/output_tokens`，旧代码读 `request_tokens/response_tokens` 导致 LLM 用量与成本恒为 0；`core/usage.py::usage_tokens()` 已兼容新旧字段，`tax_qa` / `tax_calc` 都改用。线上实测一次问答 6500/1290 tokens、成本 ¥0.015555、扣 8 积分。
35. **上传面板重做（`4f86ea7`、`9d86d8b`）**：`components/OcrImport.tsx` 从灰底原生上传控件改为虚线 dropzone + 胶囊「选择图片」按钮，支持点击和拖拽，移动端按钮整行；外层 `ScanEntryCard` 标题「扫描录入」，内层面板标题改为「上传图片」，不再重复。已用真实 Edge 截图核对样式。

## 5. 进行中 / 未完成

1. **公安联网备案未完成**：ICP 备案已完成（`湘ICP备2026061320号-1`），但公安联网备案的数据码有效期到 **2027-01-10**，按 "网站正式联通 30 日内" 要求应去 `www.beian.gov.cn` 办。ICP 与公安备案是两回事；办完拿到的公安备案号也要挂页脚。
2. **PCI v2 效度仍未达标**：BT 分数与**旧 PCI** 的 Spearman 只有 **0.509**，与 `condition_density` 0.618、`definition_density` 0.589、`exception_density` 0.455、`concept_load` 0.403，而与 `clause_depth` 0.186、`numeric_density` 0.193、`reference_centrality` 0.055 几乎无关。自定门槛 0.6 仍未过。**另需注意**：两两胜负是由 5 位评分者的 1–10 分导出的，不是新的独立标注，因此 0.509 只能算"方法一致性"而非"构念效度"。29 份样本仍偏小。
3. **规则库覆盖率低**（`engine/rule_audit.py` 实测）：29 份语料中规则型 19 份，**已建模仅 8 份（42.1%）**；量化要素 693 项中已建模 80 项（**11.5%**）。卡在"业务含义必须人工确认"，抽取器判断不了"50 万元"是门槛还是别的条件。
4. **数据库无自动备份**：`/opt/tax-data/app.db` 单点，crontab 未配。卡在运维未排期。
5. **邮箱 SMTP 是单点**：目前只配了一个 QQ 邮箱发信账号（地址在服务器 `.env`，不进仓库），日限额与风控规则不在仓库内；授权码泄露需立即在 QQ 邮箱后台重置。发信失败只会在 `journalctl -u tax-api` 留脱敏日志，尚无退信告警。
6. **家庭优化无历史版本**：`HouseholdProfile` 只存最新一份 `payload`，覆盖即丢，无审计轨迹、无对比。另外 `PUT /me/household` 与 `POST /me/household/optimize` 之间没有"先保存再算"的一致性保证。
7. **报表页未消费 `trace_steps`**：逐数字条款映射后端已产出，但 `pages/Report.tsx` 还没把它渲染成"这个数字 → 哪条条款 → 哪个引擎函数"的对照表。
8. **审计链本地只有 1 条记录**（链头 `8d23916…6fc4d3`）：本地 `audit_chain.jsonl` 是开发期产物，生产链长度 **待确认**。
9. **政策长廊截图不全**：`frontend/public/policies/` 只有 7 张（`b-01/b-02/b-04/b-05/b-06/c-04/c-06`），长廊数据 12 条，差 5 张。卡在需逐页人工核对截图与文号。
10. **账号安全**：服务器 root 口令曾在聊天中明文出现，尚未更换，也未改密钥登录。
11. **邮箱认证的边界**：老账号（`username + password` 注册、从未绑定邮箱）不能用邮箱登录/找回密码，需先登录后在个人工作台绑定；邮箱验证码登录遇到未注册邮箱会自动建号，可能与用户已有的用户名账号形成两个账号（与手机验证码登录行为一致，暂未做自动合并）。
12. **文档仍有两块没跟上**（《项目原理文档》已于 `d0a93bc` 升到 v1.3，这块已补齐）：① `README.md` 完全没有官网 / OCR / 政策监测 / 审计链 / 家庭优化 / 规则编译器章节，且第 81 行仍写"pytest 53 项"（实际 **220**）；② `docs/技术全景.md`、`docs/模型评估.md` 等过程文档没写规则编译器、审计链、时间窗、修复规划器四条新链路。**注意不要把这条当成"原理文档也落后"——原理文档已经是最新的了。**
13. **原理文档构建链很脆**（`d0a93bc` 才踩完）：`build/omml.py` 的公式转换有三处已知陷阱（嵌套 `\left…\right`、非 raw 字符串的转义污染、未登记的宏），见 §10 第 22—24 条。改 `sec_*.py` 里的任何公式后，**必须重跑构建并用 OMML 残留扫描验证**，不能只看 PDF 截图或 `get_text()`。

14. **问答同步仍有边界**：会话与笔记已落库、可跨设备；但**回答本身不做缓存**，同一问题每次都要重跑 `qa/ask`（约 10 秒）。若要提速可加"问题指纹 → 答案"缓存，但必须带上规则版本号，否则政策变了会返回旧答案。
15. **政策图谱的 21 份未挂靠政策没有详情入口**：目前只在右栏列表里显示 id 与标题，点不进去；`cites`（政策引用政策）关系只画了极淡虚线弧，没有可读的"谁引用了谁"面板。
16. **图形验证码是轻量 SVG，不是第三方行为验证码**：能挡无脑脚本，挡不住专业打码平台。若真被持续刷，需要升级到行为验证或第三方 CAPTCHA。
17. **IP 限频依赖 `X-Forwarded-For`**：当前 nginx 会写该头；若有人绕过 nginx 直打 8000 或伪造 XFF，限频会失效。生产应把 8000 只绑 127.0.0.1，并在 nginx 层清理/覆盖 XFF。
18. **项目书配图 PPT 未入库**：`docs/项目书配图/` 等目录目前是本地未跟踪文件，换机器会丢；若属于交付物，需要决定是否提交。

## 6. 下一步（按优先级）

1. **公安联网备案**：用 ICP 系统给的数据码（有效期至 2027-01-10）到 `www.beian.gov.cn` 办公安备案；拿到公安备案号后加到官网页脚，并配 `beian.mps.gov.cn` 链接。
2. **止血安全与数据**：换 root 口令 + 改密钥登录；给 `/opt/tax-data/app.db` 配每日 3:00 备份并**验证能恢复**（只备份不验证等于没备份）。
3. **注册防刷验收**：用真浏览器走一遍「图形验证码 → 获取邮箱码 → 注册 → 反复错误验证码 5 次失效 → 同 IP 第 11 次注册被拦 → `user+alias@` 被拒」；确认 QQ 邮箱日发信额度够用。
4. **邮箱认证验收**：用真实邮箱走一遍「注册收码 → 验证建号 → 退出 → 邮箱验证码登录 → 绑定/更换 → 找回密码 → 旧会话 401」。
5. **API 用量看板验收**：跑一次问答/测算与发信，确认 `/admin/usage` 的 calls / tokens / cost / 最近提问都真实增长；成本口径要向评委说明是估算。
6. **报表页接 `trace_steps`**：把后端已算好的逐数字映射在前端渲染出来——这是"可复核"最有说服力的一屏，比再加新模型划算。
7. **补文档缺口**：`README.md` 已补邮箱验证章节并把测试数改 **220**，但仍缺官网 / 审计链 / 家庭优化 / 规则编译器章节；`docs/技术全景.md` 仍缺 OCR、政策监测、规则编译器、审计链四条链路。（**《项目原理文档》已于 `d0a93bc` 补齐 PCI v2、审计链、B 端决策，此项对它不再是待办；剩下可选的增量是"官网信息架构"一节。**）
8. **补齐 5 张政策截图**，让首页轮播与政策长廊数据一致（`policyMedia.ts` 与 `policies.ts` 对账）。
9. **PCI v2 效度**：明确"与旧 PCI 相关"和"与人工评分相关"是两件不同的事，重新做一次独立人工标注再谈门槛；不要把 0.509 写成"效度达标"。
10. **官网收尾**：`?view=portal` 之外的深链分享（首页锚点）；政策卡片移动端横滑的惯性手感；官网文案与真实功能逐条对账（避免"承诺了没做的功能"）。
11. **决定项目书配图 PPT 是否入库**：不入库则需另找交付方式；入库则先清掉 `docs/.slidep/` 中间产物，只保留 PPTX 与必要截图素材。

## 7. 关键文件清单

| 文件路径 | 作用 | 是否可改 | 注意事项 |
|---|---|---|---|
| `README.md` | 对外总说明、定位、模型结论 | 可改 | 邮箱验证章节与测试数（220）已更新；仍**缺官网 / 审计链 / 家庭优化 / 规则编译器章节**，模型数仍写"三个" |
| `DEPLOY.md` | 部署手册 | 可改 | 前半是通用模板（路径 `/srv` 与 `game-1.git` 都已过时），**第四节才是真实部署**（`/opt`）；第七节是政策监测 timer |
| `HANDOFF.md` | 本交接卡 | 可改 | 交接完成后由接手人更新 |
| `backend/app/core/config.py` | 配置中心（端口/CORS/LLM/SMS/OCR/EMAIL/PNA） | 可改 | 环境变量名必须保留 `AliasChoices` 双名兼容；`app_version` 目前 `0.2.0`；`email_provider` 默认 `none` |
| `backend/app/core/mailer.py` | 邮箱验证码 SMTP 驱动 + 限频/脱敏 | 可改 | 只支持 `none / smtp`；465 走 SSL、587 走 STARTTLS；日志**绝不能打验证码**；`EMAIL_DEV_MODE` 必须叠加 `DEBUG=true` 才回码 |
| `backend/app/core/db.py` | 建表 + 手写轻量迁移 `_migrate_lightweight()` | **谨慎** | 不是 Alembic。新增字段（含 `HouseholdProfile`、`users.email / email_verified_at`）必须同步加 DDL，否则线上 500 |
| `backend/app/core/ocr.py` | 百度 OCR 客户端 | 可改 | 密钥在 `backend/.env`；**没有 mock 驱动**（已刻意删除），`none` 按未开通处理 |
| `backend/app/models/qa.py` | 问答会话 / 消息 / 笔记三表 | 可改 | 新增字段要同步 `_migrate_lightweight()`；删会话的级联删写在路由里，不靠外键 |
| `backend/app/api/v1/qa.py` | 问答 + 会话与笔记共 8 个接口 | 可改 | 会话归属校验返回 **404 而非 403**；`answer_json` 原样存结构化答案以还原回答卡 |
| `frontend/src/pages/PolicyQA.tsx` | 问答三栏工作台 | 可改 | 服务端存储，已不再使用 localStorage；发消息要先落 user 消息再调 ask；侧栏显示积分卡片与每日领取按钮 |
| `frontend/src/components/PointsCard.tsx` | 问答积分卡片 | 可改 | 个人工作台与问答侧栏共用；显示余额、可领状态、下次过期时间；领取走 `POST /qa/points/claim` |
| `backend/app/api/v1/auth.py` | 注册/登录/登出 + 手机/邮箱验证码 + 绑定 + 找回密码 + 图形验证码 | **谨慎** | 注册默认强制邮箱验证 + 图形验证码 + IP 限频；邮箱发码对 `login/reset` 不区分邮箱是否存在（防枚举），`register` 会 409；找回密码必须撤销全部旧会话 |
| `backend/app/core/captcha.py` | SVG 图形验证码生成/校验 | 可改 | 只存 hash；一次性消费、3 分钟过期、最多 5 次；改字符长度要同步改 `tests/test_email_auth.py` 的 SVG 明文读取 |
| `backend/app/core/usage.py` | 外部调用流水与成本估算 | 可改 | 成本是估算不是账单；`usage_logs` 表长期累积，后台默认只展示最近 20 条 |
| `frontend/src/pages/Login.tsx` | 登录 / 注册 / 找回密码三分区 | 可改 | 三个独立 Tab；注册必须同时有用户名、邮箱、邮箱码与图形码；手机与邮箱倒计时各自独立 |
| `frontend/src/components/EmailBindCard.tsx` | 个人工作台邮箱绑定/更换 | 可改 | 绑定必须收码；换邮箱不能直接改字段；已验证后才显示「已验证」徽标 |
| `backend/app/api/v1/admin.py` | `/admin` 管理后台接口 + `/admin/usage` 用量看板 | **谨慎** | 全部走 `CurrentAdmin`；删除用户会清业务数据但保留操作者日志；管理员不能删/停自己 |
| `frontend/src/pages/Admin.tsx` | `/admin` 后台前端 | 可改 | 独立 token `tca_admin_token`；删除/停用前必须 confirm；列表脱敏联系方式；含「API 用量」卡片与最近调用表 |
| `frontend/src/components/ScanEntryCard.tsx` | OCR 入口卡（独立组件） | 可改 | 与 `ProfileForm` 配合；展开后渲染 `OcrImport` |
| `frontend/src/components/OcrImport.tsx` | 上传图片 / 识别结果面板 | 可改 | 虚线 dropzone + 胶囊按钮；隐藏 input 仍保留 `accept`；拖拽走同一个 `pick()`；移动端按钮整行 |
| `deploy/nginx-tax-credit.conf` | 正式域名 `arllm.cn` 的 nginx 站点 | 改后必须 `nginx -t` | **不能带 `default_server`**，否则与 `tax-api` 冲突报 duplicate；80 只做 301 到 443，证书路径指向 Let's Encrypt |
| `deploy/_deploy_ip.py` | 前端 dist + nginx 一键部署 | 可改 | 幂等可重跑；SFTP `mkdir` 前要先 `stat`，否则已存在目录报错 |
| `backend/engine/*.py` | 全部数值计算 | 可改，但**必须回归** | 改任何口径都要跑 `pytest -q`（**220 项**） |
| `backend/engine/rules/compiler.py` | 规则编译器（AST 白名单 + 校验和） | **谨慎** | 白名单是安全边界：**不要为了图方便放开函数调用/属性访问/下标**，那等于让规则 JSON 变成任意代码执行入口 |
| `backend/runtime/audit.py` | 可审计证据链 | **谨慎** | 只存哈希不存原始涉税数据；改 `_record_hash` 的字段集合会让**历史链全部失效** |
| `backend/engine/credit_impact.py` | 修复档位→可退税额的换算 | 可改 | 档位表已改由 `rules/credit_rules.json` 驱动，别再写死 |
| `backend/engine/household.py` | 家庭联合扣除优化 | 可改 | 精确枚举 ≤3^4；`bonus_owner` 有校验器；**不做收入转移** |
| `backend/agents/tax_qa.py` / `tax_calc.py` | LLM 问答与解释 | 可改 | **不得让模型参与数值**；改调用要保留 timeout / retries；`tax_calc` 返回值含 `audit` 键，别丢 |
| `backend/rules/*.json` | 政策规则库（5 份） | **谨慎** | 每条须带文号 + 生效日；改完核对 `meta` 版本与 `GET /rules/summary`，并跑 `scripts/rule_diff.py` 看 diff |
| `frontend/src/App.tsx` | 页面路由、门禁、官网入口分流 | 可改 | 新增页面必须同时改 `data/nav.ts` 的 `PageKey` + `VALID_PAGES` + `NAV_GROUPS` 三处 |
| `frontend/src/types.ts` | 类型与 `emptyProfile()` | 可改 | **`emptyProfile()` 必须全空**，禁止重新塞示例数据 |
| `frontend/src/styles.css` | 主应用样式与设计令牌 | **谨慎** | 媒体查询块**必须放文件末尾**，否则被基础样式反向覆盖（踩过） |
| `frontend/src/motion/motion.css` | 全局动效类（`.hscroll` 等） | **谨慎** | `.hscroll` **绝不能**写 `scroll-snap-type: x mandatory` 或 `scroll-behavior: smooth` |
| `frontend/src/portal/portal.css` | 官网全部样式（含背景纹样与大图） | **谨慎** | 底色只能挂 `.portal-band`；`--p-seam-h` 不要拉长；`@media` 块留在末尾；**窄屏必须保留 `.jny` 的 sticky 叙事** |
| `frontend/src/portal/decor/TaxArt.tsx` | 背景大图（折线图/账页/阶梯） | 可改 | 颜色只走 `--d-*` 变量；渐变 id 必须 `useId()` |
| `frontend/src/portal/PortalPage.tsx` | 官网装配 + Lenis/ScrollTrigger/触屏判定 | 可改 | 触屏 (`hover: none` / `pointer: coarse`) 必须跳过 Lenis；滚动容器要用 `getScroller()`；新增动效要在 `gsap.context` 里注册 |
| `frontend/src/motion/useScrollProgress.ts` | 滚动进度读取 | 可改 | 必须同时监听 `scrollingElement` 与 `body`，并读 `body.scrollTop` |
| `vercel.json` / `frontend/vercel.json` | 反代目标与 SPA 回退 | **谨慎** | 两份内容需保持一致；备案完成后主入口已切域名直连，Vercel 仅备用，rewrite 仍指旧 IP，不阻塞 |
| `build/build_doc.py` + `build/sec_*.py` | 文档装配与章节（11 个文件：`build_doc` + `docxkit` + `omml` + 6 个 `sec_*` + `sec_decision`） | 可改 | 依赖本机 LibreOffice（`/c/Program Files/LibreOffice/program/soffice.exe`，不在 PATH）；公式编号按"章-序"自动分配；**改公式必须重跑 OMML 残留扫描**（§10 第 22—25 条） |
| `build/omml.py` | LaTeX 子集 → Word 原生 OMML | **谨慎** | 符号表是白名单，未登记的宏会**静默输出字面文本**；`\left…\right` 必须逐层递归配对；`EQ_NAMES` 与 `K.EQ_LOG` 数量不符会直接抛 `RuntimeError` |
| `backend/tests/` | 引擎/模型/管道/OCR/监测/审计/规则编译/时间窗/家庭回归 | 可改 | 新增计算口径必须补测试，别只改代码 |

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
  - 提交前 `pytest -q` 必须全绿（**当前 220 passed**）。
  - 改 `frontend/src` 后 `npm run build` 必须过（含 `tsc -b`）。
  - 线上更新：本地 `git push origin main`（Vercel 自动构建前端）；服务器直连 GitHub 不稳时用仓库外 `_push_bundle.py` 走 git bundle，**不要**在 fetch 失败后直接 `git reset --hard origin/main`（会用陈旧引用回退代码）。前端静态用 `deploy/_deploy_ip.py` 上传，不要手工改服务器文件。
  - 规则 JSON 里**只能写表达式**，不能写任何可执行代码；编译器的 AST 白名单是安全边界，不要放宽。
  - 审计链**只存哈希**，任何"顺手把原始输入也存一份方便调试"的改动都不许做。

## 9. 常用命令与验证方式

```bash
# ---------- 本地：后端 ----------
cd backend && D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# ---------- 本地：前端 ----------
cd frontend && npm ci && npm run dev        # http://127.0.0.1:5173
# 官网：http://127.0.0.1:5173/?view=portal

# ---------- 测试（后端 220 项）----------
D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -m pytest -q
# 只看失败摘要：... -m pytest -q --tb=short 2>&1 | tail -20
#   （注意：Windows/Git Bash 下 `... | tail -5` 偶尔拿到空输出且 Exit 0，别据此判断"没变化"）

# ---------- 规则库与审计 ----------
cd backend && python ../scripts/rule_diff.py          # 规则与基线 diff（只报差异，不自动改）
python ../scripts/validate_pci_v2.py                  # 重算 BT 分数与相关系数 → data/pci_v2.json
D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -c "import sys;sys.path.insert(0,'.');from engine import rule_audit;import json;print(json.dumps(rule_audit.audit()['coverage'],ensure_ascii=False))"

# ---------- 前端构建（官网是独立分包）----------
cd frontend && npm run build                # 产物 dist；PortalPage-*.{css,js} 是官网分包
npx vite preview --port 4180 --strictPort   # 本地起产物预览

# ---------- 政策变更检测 ----------
cd backend && python ../scripts/policy_watch.py --check     # 只看差异，不动基线
python ../scripts/policy_watch.py --confirm                 # 人工核对后更新基线

# ---------- 《项目原理文档》构建 ----------
cd <repo> && D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe build/build_doc.py
#   依赖：python-docx + pymupdf（装在 .venv-tax 里；pip 用阿里云镜像，清华镜像会 403）
#   LibreOffice 不在 PATH，必须写全路径：
"/c/Program Files/LibreOffice/program/soffice.exe" --headless --convert-to pdf --outdir docs docs/项目原理文档.docx

# 公式渲染校验（唯一可信的方式：拆 oMath 块拼 m:t 文本，搜残留宏名 + 控制字符）
D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe -c "
import re, zipfile
xml = zipfile.ZipFile('docs/项目原理文档.docx').read('word/document.xml').decode('utf-8')
blocks = re.findall(r'<m:oMath>.*?</m:oMath>', xml, re.S)
bad = [b for b in blocks if re.search(r'(ight|othing|varnothing|Longrightarrow|mathrm|mathcal|frac|tfrac|subseteq|begin)',
       ''.join(re.findall(r'<m:t[^>]*>(.*?)</m:t>', b)))]
print('公式块', len(blocks), '坏块', len(bad))   # 基线：592 / 0
"
# 注意：不要用 pymupdf 的 page.get_text() 判断——它会把公式按字形拆散，读出来必然乱码，但画面是对的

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

**服务器直连 GitHub 失败时的部署替代路径**（GitHub 时通时不通，报 `GnuTLS -110`）：

```bash
# 本机（仓库外脚本）：先打包 bundle，再推上去让服务器快进
DEPLOY_PASS=xxx D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe _push_bundle.py
# _dep.py 执行远程命令时必须屏蔽 MSYS 路径转换，否则 "/opt/deploy.sh" 会被改成 "D:/.../PortableGit/opt/deploy.sh"
MSYS_NO_PATHCONV=1 DEPLOY_PASS=xxx D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe _dep.py "/opt/deploy.sh"
```

**IP 直连部署（改了前端就重跑，幂等）**：

```bash
cd D:/qing_zhuomian_/草稿区/1/tax-credit-agent/frontend && VITE_API_BASE_URL= npm run build
DEPLOY_PASS=xxx D:/qing_zhuomian_/草稿区/1/.venv-tax/Scripts/python.exe deploy/_deploy_ip.py
curl -s http://47.95.158.86/api/v1/health   # 期望 {"status":"ok",...}
```

**服务器与 GitHub 对齐（服务器连不上 GitHub 时）**：

```bash
# 本机：只打包增量
git bundle create _update.bundle <服务器当前HEAD>..main
# sftp 传到服务器 /tmp/update.bundle，然后：
cd /opt/tax-credit-agent \
  && git fetch /tmp/update.bundle main:refs/heads/_incoming \
  && git reset --hard _incoming && git branch -D _incoming
systemctl restart tax-api && sleep 3
# 注意：fetch 失败时绝不要直接 git reset --hard origin/main（见 §10 第 28 条）
```

## 10. 已知问题与坑

1. **两个 git remote**：`origin` → `github.com/qing1989620/balance-tool.git`（**用户已明确：只推这个**），`game` → `game-1.git` 是历史遗留，`DEPLOY.md` 前半模板里的 `game-1.git` 是过时写法，别照抄。**服务器实际拉哪个 → 待确认**。
2. **两份 `requirements.txt`**：根目录（Railway）与 `backend/`（生产）内容不同。历史上漏 `sqlalchemy` 导致全新机器启动即崩。
3. **`.env` 必须在 `backend/.env` 且属主 `www-data`**：`main.py` 用 `Path(__file__).parents[1]/".env"` 定位；权限若是 `600 root`，systemd 下 `www-data` 读不到，报 `PermissionError`。
4. **Vercel 502 不是后端挂了**：`ROUTER_EXTERNAL_TARGET_CONNECTION_ERROR` 是东京边缘 → 北京源站的跨境抖动，nginx 日志同一分钟常为 200。已加中文提示 + 自动重试，根因只能靠备案后直连解决。
5. **备案已过，但 IP 直连不再托管前端**：现在 `tax-credit` 的 `server_name` 是 `arllm.cn www.arllm.cn`；直接访问 `http://47.95.158.86` 会落到 `tax-api`（default_server）的纯文本根路径 `tax-credit-agent api is running`，这不是后端挂了。主入口请用 `https://arllm.cn`；若要恢复 IP 访问前端，把 IP 加回 `tax-credit` 的 `server_name`。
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
17. **手机端动效全失效是三个根因叠加，不是"手机上动效没做"**（`bee35b7` 一次修完，别再逐个"补动画"）：
    - ① **Lenis 抢了触屏**：Lenis 在触屏上接管滚动后，`requestAnimationFrame` 驱动的进度与 GSAP ScrollTrigger 都收不到真实滚动量。修法：`window.matchMedia("(hover: none), (pointer: coarse)").matches` 为真时**根本不初始化 Lenis**。
    - ② **ScrollTrigger 只跟 `window`**：桌面端 window 是滚动容器，手机端不是。`getScroller()` 必须先判断 `body.scrollHeight > body.clientHeight`，是则用 `body`，否则 `document.scrollingElement ?? documentElement`。
    - ③ **窄屏 CSS 把 sticky 改 static**：为了防"移动端地址栏抖动"曾把 `.jny` 的 `position: sticky` 改成 `static`，结果 3×76dvh 的叙事区变成一长条纯色。修法：**窄屏保留 sticky**，`.jny-step` 叠放并加 `visibility` 控制显隐。
    - 配套：入场动画从 ScrollTrigger 改成 **IntersectionObserver**（更省事且不受滚动容器影响）；`useScrollProgress` 必须同时监听 `scrollingElement` 与 `body` 并读 `body.scrollTop`；`.hscroll` 加 `touch-action: pan-x pan-y; cursor: auto;` 让横滑交回原生。
18. **手机端"页面滚不动"先查滚动容器是谁**：`window.scrollTo` / `window.scrollY` 在这个页面读数恒为 0，真实滚动量在 `document.body.scrollTop`。Playwright 里验证滚动必须直接赋值 `body.scrollTop`，并配上真实 `mouse.wheel` / `mouse.down-move-up`（无头 Edge 的虚拟时钟下合成事件读数不可信）。
19. **审计链"8d23916…6fc4d3"这类链头是本地 `backend/data/audit_chain.jsonl` 的内容，绝不能出现在前端**：曾经 `/audit/status` 返回 `log_path`（绝对路径 `D:\...\backend\data\audit_chain.jsonl`），被前端原样显示，等于把服务器目录结构泄露给访客。已删除该字段并加回归测试 `test_status_does_not_expose_server_path`。**新增审计/诊断类接口时，默认不返回任何路径。**
20. **PCI v2 的置信区间曾退化为 `[100,100]`**：原因是 bootstrap 每一轮内部都做 min-max 归一化，重采样后排序不变 → 分数被拉满。修法是 `_to_scores` 改用**固定 logistic 映射**（几何均值为 50），bootstrap 只重采样评分者、不重算映射。同类问题：任何"每轮重算归一化"的位置都会让 CI 失效。
21. **家庭优化的 `savings` 不是 0 不代表算错**：基线假设"年终奖并入综合所得"，最优解若选"单独计税"就会产生差额（实测 2 人 + 年终奖 60000 + 1 孩 + 房贷，`savings=6210`）。写测试时要么把 `bonus` 设为 0，要么断言具体差额，**别断言 `savings == 0`**（踩过一次）。
22. **`build/omml.py` 的 `\left … \right` 不能"遇到第一个 `\right` 就停"**：`\left\{\left(i,x_i\right):…\right\}` 这种嵌套里，内层的 `\right` 会被外层误当作自己的结尾，剩下半截表达式变成裸 token，渲染成 `A(x)={i,x_ight):x_eq ar nothing}` 这类乱码。修法是 `parse_seq_depth()`——**让 `parse_item()` 递归消费内层 `\left`（连同它自己的 `\right`）**，只在当前层 `\right` 出现时收尾。任何"预扫深度计数"的写法都不对，因为内层会自己配对。
23. **非 raw 字符串里的 `$...$` 公式会被 Python 转义污染**：`"$x\neq\varnothing$"` 里的 `\v` 是**垂直制表符 0x0B**，`\n` 是换行、`\t` 是制表符、`\b` 退格、`\f` 换页。控制字符一进公式，OMML 就输出乱码。规矩：**写公式一律用 `r"..."`**；行内公式如果必须拼普通字符串，反斜杠要写成 `\\`。`d0a93bc` 修掉的正是 `sec_decision.py:57`（`\varnothing` 变成 `\x0barnothing`）与 `:267`（raw 串里多写了一个反斜杠，`\\right` 变成字面双反斜杠）。
24. **判断公式渲没渲染对，不能看 `page.get_text()`，也不能只截图**：
    - `pymupdf` 的 `get_text()` 对 Word 公式对象会**按字形拆散再重排**，读出来是乱码，但画面完全正常——按它判断会误判成"有 bug"。
    - 只截图则容易漏掉单页之外的问题。
    - 正确做法：拆 `word/document.xml` 里的 `<m:oMath>` 块、拼 `<m:t>` 文本，再搜残留宏名（`ight` / `othing` / `varnothing` / `mathrm` / `frac` / `subseteq`）和 <0x20 的控制字符。当前基线是 **592 块、零残留**，任何改动后都要回到这个数。
    - 另：`ViewImage` 对**同名同尺寸**的图有缓存，重截图要换文件名，否则看到的是上一张。
25. **`\tfrac` 之类的宏没登记就会原样输出**：`omml.py` 的 `SYMBOL` / 结构分支是白名单式的，`\tfrac` 曾经未支持（BT 的 MM 迭代公式直接显示成 `tfrac{12`）。加公式前先确认宏在不在表里；漏了不会报错，只会静默输出字面文本。

26. **CSS 变量名写错会让 SVG 变成黑色方块**：项目里白底变量是 `--color-surface`（值为 `0 0% 100%`，用时要写 `hsl(var(--color-surface))`）。本轮误写成不存在的 `var(--surface)`，`background` 失效还能被父级白底掩盖，但 SVG 的 `fill` 拿不到值会**退化成黑色**，整个图谱卡片全黑。改 SVG 颜色前先确认变量真实名字。
27. **本地反代不转发 POST body 会让所有 POST 变 422**：用 Python `BaseHTTPRequestHandler` 做截图用反代时，必须先从 `Content-Length` 读 `rfile` 再转发；漏了这一步，后端收到的 body 是 null，报 `{"detail":[{"type":"missing","loc":["body"]}]}`，看起来像前端没传参。同理 `http.server` 对 POST 不处理会返回 501。
28. **服务器 `git fetch` 失败时绝不能 `git reset --hard origin/main`**：服务器上 `origin/main` 是**上次 fetch 成功时的陈旧引用**，reset 会把工作树**回退**到那个旧提交（本轮就这么把刚 sftp 覆盖的三个文件退回旧版，接口立刻 502）。正确做法是走 §9 的 bundle 路径，`git fetch <bundle> main:refs/heads/_incoming` 成功后再 reset。
29. **`systemctl restart tax-api` 之后立刻 curl 会拿到 502**：uvicorn 还没起监听，nginx 反代 8000 失败。等 2—3 秒再探测；判断"是否真挂了"要看 `journalctl -u tax-api` 有没有 `Application startup complete`。
30. **政策速览的光晕配色比例**：暖黄面积过大（640×340、透明度 0.45）会把整块舞台染黄发闷，正确配比是**青绿为主（0.72）、砖红次之（0.36）、暖黄只做点缀（0.26、面积压到 520×300）**。改配色后务必用 1440 宽度截图复核，不要凭想象。
31. **邮箱验证的部署顺序不能反**：新版注册强制 `email + code`。必须先在服务器 `.env` 配好 `EMAIL_PROVIDER=smtp` 并实测能发信，再同步前后端；否则新用户注册会被 503 挡住。若暂时没有 SMTP，先把 `EMAIL_REQUIRE_FOR_REGISTER=false`，但前端注册表单仍要求邮箱码，需同步回退前端，不建议。
32. **QQ 邮箱填的是 SMTP 授权码，不是登录密码**：`smtp.qq.com:465` + SSL；授权码 16 位，在 QQ 邮箱网页端「设置 → 账户 → POP3/SMTP 服务」生成。报 `535 Authentication failed` 基本是填了登录密码或授权码已重置。日志只打脱敏邮箱，不打码。
33. **邮箱表与唯一索引要一起迁移**：`users.email` 是 `unique=True`，旧库还要 `CREATE UNIQUE INDEX ... WHERE email IS NOT NULL`（SQLite 允许多个 NULL）。只加列不加索引会出现两个账号绑同一邮箱；只加索引不改 `_migrate_lightweight()` 则旧库启动后查询 500。
34. **找回密码必须撤销旧会话**：`/auth/email/reset` 成功后执行 `UPDATE user_sessions SET revoked=1`，否则 stolen token 仍能继续用。改这段时别只改密码哈希。
35. **管理员账号只在首次启动种子**：`db._seed_admin()` 只在用户名不存在时创建；改 `ADMIN_PASSWORD` 不会重置已有管理员。要换密码要么直接改库里的 `password_hash`（scrypt），要么删掉 `admin` 行后重启（会按 `.env` 重新种）。管理员密码只在服务器 `.env`，不进仓库。
36. **HTTPS 已切正式域名证书**：`arllm.cn` / `www.arllm.cn` 用 Let's Encrypt 正式证书，`deploy/nginx-tax-credit.conf` 是唯一线上配置源；80 端口只做 301 到 443。证书由 certbot 自动续期，不要再用自签 IP 证书。
37. **注册防刷（`2a24e9c`）**：注册页走 `GET /auth/captcha` 取图形验证码，`POST /auth/register` 和 `POST /auth/email/send`（purpose=register）都要求 `captcha_id + captcha_code`；图形码一次性消费、只存 hash、3 分钟过期、最多 5 次。注册和发码分别按 IP 当日限额（默认 10 / 30 次），注册邮箱拒绝 `+` 子地址。测试 `tests/test_email_auth.py` 会从 SVG 中读回验证码明文锁定前后端契约。
38. **公安联网备案不是 ICP 备案**：ICP 主体号 `湘ICP备2026061320号`，网站展示号 `湘ICP备2026061320号-1`；公安备案另去 `www.beian.gov.cn`，数据码有效期至 2027-01-10。两个备案号都要挂页脚，别互相替代。
39. **改图形验证码契约要同步测试**：`tests/test_email_auth.py::_captcha()` 用 `<text[^>]*>([^<]*)</text>` 从 SVG 中读回 4 位明文。若把验证码改成图片或其他长度，这个函数会先挂，别以为是后端坏了。
40. **IP 限频依赖 `X-Forwarded-For`**：`_client_ip()` 优先取 XFF 第一段，nginx 会写这个头；但攻击者若能直连 8000 或伪造 XFF，限频可被绕过。生产应确保 8000 只监听 `127.0.0.1`，并在 nginx 里覆盖 XFF。
41. **用量看板的成本不是账单**：`usage_logs.cost_cny` 用 `tokens × 单价` 估算，单价来自 `LLM_COST_INPUT_PER_1M / LLM_COST_OUTPUT_PER_1M`；DeepSeek 分峰谷价、缓存命中价，这里没有建模。对外只能说"估算"，别当作财务口径。
42. **积分按成本扣，不是按次数扣**：`points_to_charge()` 用 `ceil(cost_cny * 500)`，最低 1 分；改 `QA_POINTS_PER_CNY` 会同时改变"150 分 ≈ 多少钱"的口径。每日 150 分必须手动 `POST /qa/points/claim`，GET 余额不会自动发。`/qa/ask` 先查余额再调模型、答完按实际 cost 扣，**没有并发预扣锁**：同一账号并发请求在余额极低时可能有一两次穿透，后续若要严格需加预扣/结算或用户级锁。

## 11. 新账号接手注意事项

- **先读哪些文件（按顺序）**
  1. `README.md` —— 全貌、定位、模型结论与"不能破的边界"（注意其数字与官网/审计链/家庭优化章节已过时，且仍写"三个模型"，实际是六个）。
  1b. **`docs/项目原理文档.pdf`（v1.3，126 页）** —— 系统性理解这个项目最快的入口。第 5—6 章是引擎与六个模型，第 7—9 章是经济学解释层，第 10—11 章是 B 端决策与可审计性，第 12—19 章是系统、测试、创新、局限、部署。每个公式都对应代码里的真实变量名。
  2. `DEPLOY.md` **第四、七节** —— 真实拓扑（`/opt` 路径、systemd、nginx、反代）与政策监测 timer。前三节是通用模板。
  3. `backend/app/core/config.py` —— 全部环境变量与默认值，比文档准。
  4. `backend/engine/models.py` + `backend/app/schemas/requests.py` —— 数据结构，改接口前必看。**重点看 `TraceStep`**：所有对外数字都应该能追到条款。
  5. `backend/engine/rules/compiler.py` 顶部文档字符串 —— 规则层设计边界（为什么不用 Catala/DMN、AST 白名单限什么）。
  6. `backend/runtime/audit.py` 顶部文档字符串 —— 审计链存什么、不存什么。
  7. `frontend/src/App.tsx` + `frontend/src/data/nav.ts` —— 页面清单、导航分组、建档门禁、官网入口分流。
  8. `frontend/src/portal/portal.css` 顶部变量区 —— 官网的配色/过渡/纹样全部集中在那里。
  9. `docs/技术全景.md`、`docs/模型评估.md` —— 自评与已知短板（含负面结果）。

- **不要先做什么**
  - 不要跑 `git clean` / `git checkout -- .`：会带走未入库的 DB、PDF、截图。
  - 不要删 `backend/data/` 下任何东西；不要在没有备份时对 `/opt/tax-data/app.db` 执行迁移。
  - 不要把 `.env` 覆盖成 `.env.example`（会清空 `DEEPSEEK_API_KEY` 与百度 OCR 密钥）。
  - 不要在 Vercel 上尝试 Python 函数。
  - 不要为了"好看"给新用户预填任何示例数据 —— 上一轮就是因此返工。
  - 不要用 `git push game main`（那个 remote 已废弃）。

- **有疑问先问什么**
  1. 服务器 `/opt/tax-credit-agent` 的 git remote 到底指向哪个仓库（`balance-tool` 还是 `game-1`）？这决定 push 到哪里才算生效。
  2. 公安联网备案办了没有？数据码有效期到 2027-01-10，办完后公安备案号也要挂页脚。
  3. 这个项目的验收场景与截止时间（课程 / 大创 / 参赛）？决定优先级是先补文档还是先补功能。
  4. `47.95.158.86` 的 root 口令是否已更换？未换之前不要在共享环境里贴任何服务器输出。

## 12. 待确认问题

- [ ] 服务器 `/opt/tax-credit-agent` 的 git remote 指向（`balance-tool.git` 还是 `game-1.git`）—— 本地已确定只推 `origin`（balance-tool），服务器侧仍未核实。
- [ ] `/opt/deploy.sh` 的实际内容与执行身份（DEPLOY.md 只记了路径，未记内容）。
- [ ] 阿里云安全组入方向 443 是否已放行（DEPLOY.md 待办写"80/443 当前 80 不通"，但线上 80 已通，状态可能已变）。
- [ ] `backend/data/app.db`（本地）里是否已有真实用户数据，还是只有开发期账号。
- [ ] **生产环境审计链长度与链头**（本地只有 1 条记录、链头 `8d23916…6fc4d3`；生产 `/opt/tax-data/` 下是否有独立 `audit_chain.jsonl`、写了多少条）。
- [x] ~~`/audit/*` 是否要加登录门禁~~ —— 已在 `01a4986` 给五个接口统一挂 `CurrentUser`，并有接口级 401 回归。
- [ ] **邮箱 SMTP 的归属与额度**：当前用一个 QQ 邮箱的 SMTP 授权码发信（地址在服务器 `.env`）；这个邮箱是项目专用还是个人邮箱？QQ 免费邮箱日发信上限较低，答辩集中注册/找回时是否够用？
- [x] ~~邮箱认证上线后 GitHub 是否同步~~ —— 已推 `origin/main`，Vercel 备用入口按 main 自动构建。
- [ ] `TAX_AGENT_MODEL` 生产用的是 `deepseek-flash` 还是 `deepseek-v4-pro`（本地为 `flash`）。
- [ ] 5 位 LLM 评分者的 prompt 与温度是否固定（影响 PCI v2 可复现性），见 `scripts/llm_rate_policies.py`。**注意 `pci_v2.json` 的 `notes` 明确写了"两两胜负由评分者的 1–10 分导出，不是新的独立标注"**——如果要做真正的构念效度，需要重新独立标注。
- [ ] PCI v2 的 0.509（BT vs 旧 PCI）应如何对外表述：是"方法一致性"还是"效度"？文档口径需统一，不能含糊成"效度已达 0.51"。
- [ ] 项目性质与验收标准（课程作业 / 大创 / 竞赛）及截止时间，仓库内无记录。
- [ ] 百度 OCR 免费额度（1000 次/月）何时耗尽、超额后是否切 `http` 驱动。
- [x] ~~`d0a93bc` 与 `463a1f2` 还没 push~~ —— 已在 `75e41f0` 一并推送。`47b5495` 已同步到服务器（bundle），GitHub 是否已推见上一条。
- [x] ~~域名备案进度~~ —— ICP 已通过，`湘ICP备2026061320号-1` 已挂页脚；域名 + 正式 HTTPS 已切。
- [ ] **公安联网备案是否完成**：数据码有效期至 2027-01-10，办完后公安备案号也要挂页脚。
- [ ] **项目书配图 PPT 是否入库**：当前 `docs/项目书配图/` 等目录未跟踪，换机器会丢。
- [ ] **问答是否需要答案缓存**：同一问题每次都跑 10 秒。若加缓存，键必须是「问题指纹 + 规则版本」，否则政策更新后会返回旧答案。
- [ ] **政策图谱 21 份未挂靠政策要不要给详情入口**：现在只在侧栏列 id 与标题，点了没下文。
- [ ] 《项目原理文档》是否要加一节"官网信息架构"（目前 19 章里没有官网 / 前端工程之外的介绍，只在第 15 章讲了前端工程本身）。
- [ ] 文档 v1.3 里"六个模型"的表述是否要与 `README.md`、官网文案统一（多处仍写"三个模型"，对外口径需一致）。
