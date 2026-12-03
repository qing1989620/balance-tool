# 税信推演 · 政策适配与利益推演平台

C 端面向个人纳税人，B 端面向代账机构与中小企业。两端共用一套政策规则库与确定性推演引擎。

## 一句话定位

- **B 端**：官方系统告诉你"你现在几级、能退多少"；这个工具告诉你"**先补缴还是先申请，哪条路净现金流最大**"。
- **C 端**：个税 App 告诉你"能扣多少"；这个工具告诉你"**我漏了哪几项、什么时候必须办、办错会损失多少**"。

## 仓库结构

```
tax-credit-agent/
├── backend/                      # 独立后端，只暴露 /api/v1，不托管前端
│   ├── app/
│   │   ├── main.py               # FastAPI 装配：CORS、路由、.env 加载
│   │   ├── core/config.py        # 配置（端口、CORS、LLM）
│   │   ├── api/
│   │   │   ├── deps.py           # 租户与引擎依赖注入
│   │   │   └── v1/               # 按领域拆路由
│   │   │       ├── system.py     # health / meta / rules / tools
│   │   │       ├── credit.py
│   │   │       ├── refund.py
│   │   │       ├── decision.py
│   │   │       └── qa.py
│   │   └── schemas/requests.py
│   ├── agents/                   # Agent 层（只编排，不计算）
│   ├── engine/                   # 确定性计算引擎（纯函数）
│   ├── rules/                    # 政策规则库（JSON，带文号/时效）
│   ├── runtime/                  # 工具注册、权限、trace、任务状态
│   ├── tests/                    # 引擎回归测试（14 项）
│   ├── requirements.txt
│   ├── .env.example
│   └── pytest.ini
│
├── frontend/                     # 独立前端，后端地址由环境变量决定
│   ├── src/
│   │   ├── api.ts                # 统一 API 客户端（VITE_API_BASE_URL）
│   │   ├── motion/               # 21 项动效库
│   │   ├── pages/
│   │   └── components/
│   ├── .env.example
│   └── vite.config.ts            # 开发时代理 /api → :8000
│
├── scripts/                      # 一键启动
│   ├── dev-backend.ps1
│   └── dev-frontend.ps1
└── docs/                         # 截图
```

## 启动

两个终端，或直接跑脚本。

**后端**

```powershell
.\scripts\dev-backend.ps1
# 等价于：
# cd backend
# python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API：http://127.0.0.1:8000/api/v1
- 文档：http://127.0.0.1:8000/docs

**前端**

```powershell
.\scripts\dev-frontend.ps1
# 等价于：
# cd frontend && npm run dev
```

- 页面：http://127.0.0.1:5173

**测试**

```powershell
cd backend
python -m pytest -q   # 53 项：引擎 14 + 时点决策 7 + 模型 8 + 数据管道 24
```

## 前后端约定

| 项 | 约定 |
|---|---|
| API 前缀 | `/api/v1`，后端不托管静态文件 |
| 后端地址 | 前端读 `VITE_API_BASE_URL`；留空则走 Vite 代理 |
| 跨域 | 后端读 `CORS_ORIGINS`（逗号分隔白名单） |
| 租户 | 请求头 `X-Tenant-Id` / `X-Tenant-Role`，缺省为单租户演示 |
| 模型状态 | `GET /api/v1/meta` 返回模型名与是否就绪，前端侧栏展示 |

## LLM 配置

`backend/.env`（从 `.env.example` 复制）：

```ini
TAX_AGENT_PROVIDER=deepseek
TAX_AGENT_MODEL=deepseek-flash     # 成本优先；需要更强推理改 deepseek-v4-pro
DEEPSEEK_API_KEY=sk-***
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

- **默认 `deepseek-flash`**：当前可用模型里最便宜的一档，问答与解释足够用。
- 不填 key 时自动降级：确定性链路照常跑，问答返回规则库检索结果，不伪造回答。
- 模型只做意图理解与结果解释，**所有数值由 `engine/` 计算**。

## API 一览

| 方法 | 路径 | 说明 | 是否用模型 |
|---|---|---|---|
| GET | `/api/v1/health` | 健康检查 | 否 |
| GET | `/api/v1/meta` | 版本、模型状态、规则库版本 | 否 |
| GET | `/api/v1/tools` | 工具清单与风险级别 | 否 |
| GET | `/api/v1/rules/summary` | 规则库元信息 | 否 |
| POST | `/api/v1/credit/evaluate` | 信用推演 | 否 |
| POST | `/api/v1/credit/repair-preview` | 修复空间模拟 | 否 |
| POST | `/api/v1/refund/evaluate` | 留抵退税测算 | 否 |
| POST | `/api/v1/decision/simulate` | 三路径对比 | 否 |
| POST | `/api/v1/decision/full` | 信用+退税+路径+trace | 否 |
| POST | `/api/v1/decision/explain` | 在 full 之上生成解释 | **是** |
| POST | `/api/v1/qa/ask` | 政策问答 | **是** |

分档的原因：总览页每次刷新都会调 `full`，不能让它消耗 token；解释与问答按需触发。

## 基础功能（对应计划书）

| 页面 | 功能 | 数据来源 |
|---|---|---|
| 总览 | 一次跑完信用→退税→决策，给出推荐路径 | `decision/full` |
| 政策长廊 | 12 条真实政策海报，横向浏览，附文号与原文链接 | 本地 `data/policies.ts` |
| 联合决策 | 三条路径（不修复/即时补缴/守信加分后）净现金流对比 | `engine/cashflow.py` |
| 信用体检 | 起评分+扣分明细+不可评A情形+修复空间 | `engine/credit.py` |
| 退税测算 | 五项资格校验+行业分档+计算轨迹 | `engine/refund.py` |
| 政策问答 | 规则库检索+结构化回答（带文号条款） | `qa/ask` |

## 双端功能

**C 端（个人）**

| 功能 | 对应痛点 | 输出 |
|---|---|---|
| 专项附加扣除体检 | 七项漏填、标准过时 | 逐项判断 + 每月可扣金额 |
| 年度汇算试算 | 不知道补还是退 | 应补/应退 + 免办判断 |
| 年终奖最优拆分 | 单独还是并入 | 两算法对比 + 临界点提示 |
| 个人养老金抵税测算 | 存多少才划算 | 省税金额 + 领取测算 |
| 灵活就业参保规划 | 60%–300% 怎么选 | 月缴 + 养老金预估 + 4050 资格 |
| 重点群体优惠匹配 | 不知道自己符合 | 可享额度 + 申领路径 |

**B 端（机构）**

| 功能 | 对应痛点 | 输出 |
|---|---|---|
| 信用体检 | 不知道扣在哪 | 模拟等级 + 扣分明细 + 阻断项 |
| 留抵退税测算 | 有没有资格、能退多少 | 五项校验 + 分档金额 + 轨迹 |
| 联合决策 | 先补缴还是先申请 | 三条路径净现金流 + 推荐 |
| 修复时点排布 | 何时修复最划算 | 审核周期与等待期序列 |
| 政策适配 | 能享哪些 | 按行业/规模/信用等级匹配 |
| 用工合规测算 | 社保、残保金的隐性成本 | 成本增量 + 风险点 |
| 实缴倒计时 | 2027-06-30 认缴期 | 缺口 + 减资/实缴方案 |

## 模型工作台（已接入平台）

`?page=models` 是三个模型的可交互界面，不是静态图：

| 区块 | 内容 | 数据来源 |
|---|---|---|
| M1 | 18 份政策 PCI 排名 + 效度诊断 | `GET /analysis/pci`、`/analysis/validation` |
| M2 | 相对最优日的损失曲线、等级跃迁、可行窗口 | `POST /analysis/plan` |
| M3 | 三层漏斗 + P10/P50/P90 + 相关性切换 | `GET /analysis/funnel/{key}?correlation=` |
| 效度 | 5 位独立评分者对照 + 一致性 | `GET /analysis/ratings` |
| 审计 | 规则库覆盖率与未建模清单 | `GET /analysis/audit` |
| 图谱 | 政策引用网络（文件级） | `GET /analysis/graph` |

### 一个刻意改过的可视化

M2 最初画"净收益随申请日变化"，结果是一条水平线——退税额 950 万、资金成本几千元，差两个数量级，图没信息量。改成画**相对最优日的损失**后才有意义：等 180 天累计损失 14,548 元，占退税额 0.15%。

这反而给出一个更深的结论：**"什么时候申请"远不如"有没有资格"重要**。错过窗口损失 950 万，选错日子只损失 1.5 万。

## 部署（Vercel）

采用**单函数**方案：Vercel 的 FastAPI 框架预设会把所有请求路由到根目录 `main.py` 的 `app`，
前端构建产物由同一个 FastAPI 托管。一次部署同时上线前端与接口，不需要配 rewrites。

```
main.py             # Vercel 入口，暴露 app（由框架预设自动识别）
vercel.json         # 只配置前端构建命令
requirements.txt    # 函数依赖（含 psycopg）
frontend/           # 构建产物在 frontend/dist，由 FastAPI 托管
```

> **不要在 `vercel.json` 的 `functions` 里写 `main.py`**。
> Vercel 要求该字段的键必须位于 `api/` 目录内，声明根目录文件会触发
> `unused_function` 校验失败，导致整个构建报错、线上继续跑旧版本。
> 根目录入口交给框架预设自动识别即可。

### 必须配置的环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `DATABASE_URL` | **是** | Postgres 连接串。**不能用 SQLite**——serverless 文件系统临时，重启即丢 |
| `DEEPSEEK_API_KEY` | 否 | 不填则问答降级为规则检索，其余功能正常 |
| `CORS_ORIGINS` | 否 | 同域部署可留空；前后端分域时填前端域名 |

### 数据库

Vercel 本身不提供数据库，任选其一：

- **Neon**（免费额度够用）：创建项目后复制连接串
- **Supabase**：Project Settings → Database → Connection string
- **Vercel Postgres**：Storage 里一键创建

代码会自动把 `postgres://` 改写成 `postgresql+psycopg://` 并补 `sslmode=require`，连接串可原样粘贴。

建表在函数冷启动时自动执行（`create_all`，幂等）。生产环境建议换 Alembic 迁移。

### 本地与线上的差别

| 环境 | 数据库 | 前端 |
|---|---|---|
| 本地 | SQLite `backend/data/app.db` | Vite dev server，`/api` 代理到 8000 |
| Vercel | Postgres | `frontend/dist`，由 FastAPI 托管 |

同一套代码，两套装配，业务逻辑零改动。

### 路由约定

接口同时挂载在 `/api/v1` 与 `/v1` 两个前缀下，兼容 Vercel 可能剥离 `/api` 的情况。
健康检查另有 `/healthz`，不依赖数据库。

## 用户系统（C 端）

用户名 + 密码注册登录，数据按用户隔离。邮箱验证、找回密码留待后续。

| 项 | 实现 |
|---|---|
| 存储 | SQLite（`backend/data/app.db`），SQLAlchemy 2.0，WAL + 外键 |
| 密码 | scrypt（n=2^14，标准库），加盐存 `salt$hash`，不存明文 |
| 会话 | 随机 32 字节 token 存 `user_sessions` 表，14 天过期，可撤销 |
| 隔离 | 所有业务表带 `user_id`，查询强制过滤；未登录一律 401 |
| 审计 | `audit_logs` 记录注册、登录、登录失败、登出，含 IP |
| 前端 | `localStorage` 存 token，请求自动带 `Authorization: Bearer` |

### C 端能力

| 功能 | 说明 |
|---|---|
| 扣除体检 | 按收入、家庭结构算七项应扣，对比已申报，算出漏填金额与少省的税 |
| 七项明细 | 每项给出依据（如"非独生子女，单人分摊上限"）与申报状态 |
| 个人养老金 | 存多少、当年省多少、扣 3% 后净收益、存满场景 |
| 政策日历 | 三项时点（12 月确认、3–6 月汇算、12/31 缴存）标注进行中/未开始与剩余天数 |

接口：`POST /auth/register`、`POST /auth/login`、`POST /auth/logout`、`GET /auth/me`、`GET|PUT /me/profile`、`GET|PUT /me/declarations`、`GET /me/deduction-check`、`GET /me/pension`、`POST /me/settlement`、`GET /me/timeline`。

数据默认只存本机，不上传第三方。

## 数据管道

数据全部来自公开网页，不接税企直连。链路：**采集 → 预处理 → 建模**。

```
backend/pipelines/extract.py       清洗 / 中文数字归一化 / 条款切分 / 要素抽取
backend/pipelines/preprocess.py    批量处理 + 质量报告
backend/data/policies_corpus/      29 份原文（含 url / 字数 / sha256 / 抓取时间）
backend/data/structured/           29 份结构化 JSON
backend/data/quality_report.json   质量诊断
```

**中文数值归一化**是这条链路最关键的一步。《增值税法》里税率写作「百分之十三」而不是「13%」，不做归一化会漏掉全部税率。已支持 `十三 / 二十 / 一百二十 / 两千 / 十万 / 一万二千 / 十三点五` 等形式，并保留金额原单位（`一万元` → `1万元`）。

要素抽取覆盖八类：文号、生效日、截止日、金额、比例、期限、主体、行业，每条带前后 24 字原文片段可回溯。

**质量报告把低质量分成三类**，而不是笼统标"差"：

| 诊断 | 判据 | 含义 |
|---|---|---|
| 抓取不完整 | 正文 < 800 字 | 页面没抓全，换源重抓 |
| 纲领性文件，无量化要素 | 量化信号为 0 | 文件本身不讲钱和比例，合理 |
| 抽取不全 | 有信号但未抽到 | 需补规则 |

实测：29 份平均完整度 58.6%，条款长度中位数 184 字，抽出要素 882 条（去重）。

一条不能破的边界：**M2 的规则库不是从抽取结果自动生成的**。抽取器能认出"50 万元"这个数字，但判断不了它是"新增留抵门槛"还是别的条件。结构可以自动生成，业务含义必须人工确认。

详细方法见 `docs/数据管道.md`。

## 效度诊断（含一个负面结果）

用 Halstead 度量做交叉验证，结果不理想但诊断出了原因：

| 对比 | Spearman |
|---|---|
| PCI vs Halstead 体积 V | +0.19 |
| 字数 vs Halstead 体积 V | **+0.76**（V 测的是体量） |
| PCI vs 字数 | **-0.16**（PCI 已做长度归一化） |
| **PCI vs Halstead 密度 V/千字** | **+0.58** |

去除长度效应后中等相关。

**后来补了人工评分对照**：5 个专业视角（税务师、会计、税务干部、法学研究者、企业主）独立给 18 份政策打分，结果——

| 指标 | 数值 |
|---|---|
| 评分者间一致性 | 0.604 |
| **PCI vs 人工均分** | **0.515** |
| 平均分歧 | 1.67 分 |

**0.515 未达 0.6 门槛，按自定标准属于"未通过"。** 原因是 PCI 只测结构复杂度，不测概念抽象度：预算报告结构简单但内容专业，个税法条文简洁但概念密集。改进方向是加术语抽象度指标，而不是调权重。

## 规则库审计

| 指标 | 数值 |
|---|---|
| 语料 | 29 份（规则型 19、叙述型 10） |
| 规则型覆盖 | **3 / 19（15.8%）** |
| 量化要素建模率 | **31 / 693（4.5%）** |

未建模的规则型文件：专项附加扣除、残保金、注册资本、重点群体、延迟退休、年终奖、劳动争议。

所以准确说法不是"建成了政策库"，而是"完成了覆盖 27% 规则型文件的政策库原型"。

M3 的独立性假设也做了改进：加入 Gaussian copula 后，中位数几乎不变，但 P10–P90 区间宽度增加 30%，说明原来**低估了不确定性**。

完整自评（含与 TCI / PDMP / 微观模拟的差距）见 `docs/模型评估.md`。

## 三个可计算的模型

痛点不能只停留在业务描述。项目把五类痛点翻译成三个可计算的问题，并已在真实语料上跑出结果。

| 模型 | 解决的问题 | 方法 | 结果 |
|---|---|---|---|
| **M1 政策复杂度指数（PCI）** | "看不懂"无法度量 | 六指标（条件/嵌套/例外/跨文引用/阈值/术语）对数压缩后加权 | 18 份语料：3 复杂 / 11 中等 / 4 易读 |
| **M2 信用时点决策** | "什么时候办最划算" | 有限期状态枚举，精确求最优停时 | 补缴即够级时最优日=第 3 天；需跨级时=第 153 天 |
| **M3 触达漏斗** | "鸿沟有多大"没人算过 | 分层区间 + 蒙特卡洛，报 P10/P50/P90 | 留抵退税覆盖率 2.82%，个人养老金 1.43%，创业扣减 0.55% |

**M2 的关键结论与直觉相反**：补缴后如果已经够 A/B 级，最优申请日就是修复完成当天——继续等待只会增加资金占用，不会增加退税额（退税额只卡等级门槛）。只有当补缴后仍不够级、需要靠"整体守信修复"逐月加分跨级时，"等一等"才有价值，且临界点可以被精确算出来。

**M3 的价值在于指出漏在哪一层**：留抵退税的漏损主要在"行业归属"（留存 30%）与"50 万元门槛"（留存 15%）；创业扣减的漏损在"知晓率"与"申领率"。这比"政策鸿沟具有规模性"这句定性描述有用得多。

相关文件：

```
backend/engine/pci.py              # M1
backend/engine/credit_plan.py      # M2
backend/engine/policy_funnel.py    # M3
backend/data/policies_corpus/      # 18 份政策原文 + 抓取元信息
backend/data/pci_report.json       # PCI 排名结果
scripts/crawl_policies.py          # 增量抓取（间隔 1.5s，记录哈希）
scripts/analyze_pci.py             # 生成排名报告
scripts/validate_pci.py            # 效度诊断（Halstead 交叉验证）
scripts/llm_rate_policies.py       # 5 位评分者人工对照（LLM-as-annotator）
```

API：`GET /api/v1/analysis/pci`、`POST /api/v1/analysis/plan`、`GET /api/v1/analysis/funnel/{key}`

## 政策长廊

`frontend/src/data/policies.ts` 维护 12 条海报数据（C 端 6 条、B 端 6 条）。入库标准：**文号、生效日、官方链接三者齐全**，缺一不上墙。

页面支持 `?audience=c` / `?audience=b` 直接筛选，便于答辩时切视角。

## 视觉系统（参照 zhishi-web「安静工作台」）

设计令牌集中在 `frontend/src/styles.css` 的 `:root`，页面不得硬编码颜色。

| 维度 | 取值 |
|---|---|
| 主色 | 青灰 `hsl(176 14% 55%)` |
| 强调 | 雾感橙 `hsl(20 70% 55%)` |
| 背景 | 暖白 `hsl(30 17% 98%)` |
| 圆角 | 8 / 12 / 16 / 20 / 24 |
| 阴影 | xs 轻贴边，sm 起才有投影 |
| 动效 | 90–200ms，`ease-out-soft` |
| 字体 | Noto Sans SC → PingFang SC → 微软雅黑 |

布局：浅色暖灰侧栏（右侧 12px 圆角、可折叠到 76px）、内容 1240px 限宽、卡片 24px 圆角、按钮胶囊形。窄屏（<900px）侧栏转顶部横条。

## 动效清单（21 项）

| 编号 | 动效 | 实现 | 落点 |
|---|---|---|---|
| 01 | 缓动 Easing | `--ease-out` + `useCountUp` | 全局 |
| 02 | 弹簧 Spring | `--ease-spring` + `useSpringNumber` | 信用得分 |
| 03 | Fade·Slide·Scale | `Reveal` | 各卡片 |
| 04 | 按行显现 Line reveal | `Reveal variant="line"` | 分段内容 |
| 05 | 交错出现 Stagger | `Stagger` | 指标卡、路径卡 |
| 06 | 模糊显现 Blur | `Reveal variant="blur"` | 页面副标题 |
| 07 | 揭示 Reveal | `Reveal variant="clip"` | 路径区、回答卡 |
| 08 | 流光文字 Shimmer | `ShimmerText` | 品牌名 |
| 09 | 按字符显现 | `SplitText` | 各页标题 |
| 10 | 乱码解码 Scramble | `ScrambleText` | 加载态 |
| 11 | 文字变形 Morph | `MorphText` | 首页"解释/编排/复核" |
| 12 | 打字机 Typewriter | `Typewriter` | 问答结论 |
| 13 | 平滑滚动 | `ScrollProgressBar` + `scroll-behavior` | 切页 |
| 14 | 滚动触发 | `useScrollProgress` + IO | 所有 Reveal |
| 15 | 视差 Parallax | `Parallax` | 首页光晕 |
| 16 | 固定叙事 Sticky | `StickyStory` | 联合决策页 |
| 17 | 滚动缩放 | `ScrollZoom` | 信用体检 |
| 18 | 图片序列 | `ImageSequence`（28 帧 canvas） | 退税页 |
| 19 | 横向滚动 | `HorizontalScroll` | 行业分档 |
| 20 | 滚动吸附 | `scroll-snap` | 行业分档 |
| 21 | 跑马灯 Marquee | `Marquee` | 首页政策条 |

无障碍：`prefers-reduced-motion` 下全部降为 1ms；`?still=1` 关闭动效供截图/打印。
调试：`?probe=1` 显示横向溢出探针。

## 工程理念落点

| 理念 | 实现 |
|---|---|
| Orchestration | 只有两个 Agent；测算主链路是确定性 workflow |
| 工具权限 | 三级风险分级，`dangerous` 需审批且限管理员 |
| 记忆与状态 | 会话上下文 + JSON checkpoint |
| 可观测 | 每次引擎调用产生 span，可落盘回放 |
| 可评测 | 14 项引擎回归测试 |
| 网关 | 未实现；`TenantContext` 已预留多租户 |

## 三条不能破的边界

1. **不做算术的模型**：数值全部由 `engine/` 计算，模型只解释。
2. **不碰真实涉税数据**：不接电子税务局、不申请乐企直连。
3. **不替代专业判断**：输出标注"仅供专业复核"。

## 下一步

1. 规则库接 BM25 + 向量混合检索（当前是 bigram + 领域词表）
2. 任务队列与断点续跑
3. 多租户配额与审计日志
4. 规则版本切换（按历史期间取当时口径）
