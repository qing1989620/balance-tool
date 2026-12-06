"""第 7—11 章：Agent 框架、用户系统、API、前端、测试与评测。"""

from __future__ import annotations

import docxkit as K


def build(doc):
    _chapter7(doc)
    _chapter8(doc)
    _chapter9(doc)
    _chapter10(doc)
    _chapter11(doc)


# =====================================================================
# 第 11 章　Agent 框架
# =====================================================================

def _chapter7(doc):
    K.start_chapter("12")
    K.h(doc, 1, "第 12 章　Agent 框架与大模型边界")

    K.h(doc, 2, "10.1　为什么脚手架选 Pydantic AI")
    K.p(doc, "选 Pydantic AI 而不是 LangChain，核心理由只有一条：**它把「输出必须符合某个类型」变成框架级约束，"
             "而不是靠 prompt 祈祷。** 财税场景里，模型输出里混进一个错数字的代价很高，"
             "因此「结构化输出 + 校验失败可重试」比「链式调用方便」重要得多。")
    K.p(doc, "具体带来三个能力：`output_type` 声明输出模型，框架负责把模型返回的文本解析成该类型、"
             "校验失败自动重试；`deps_type` 声明依赖注入类型，工具函数能拿到强类型的上下文而不是裸 dict；"
             "`@agent.tool` 装饰器直接从函数签名生成 JSON Schema，不需要手写 function-calling 描述。")

    K.h(doc, 2, "10.2　目录结构与分层意图")
    K.code(doc, """backend/agents/
├─ base.py            Agent 工厂：按 provider 造模型（test / deepseek / openai）
├─ deps.py            依赖对象：租户上下文 + 三个引擎句柄
├─ tools.py           五个工具的函数实现 + 注册表 + 风险分级
├─ tax_calc.py        确定性 workflow：按固定顺序调引擎
├─ tax_qa.py          单 Agent：自己决定是否调检索工具
├─ instructions/
│   ├─ tax_calc.py    测算 Agent 的系统提示词
│   └─ tax_qa.py      问答 Agent 的系统提示词
└─ outputs/
    ├─ tax_calc.py    CalcOutput：数值 + 来源标注
    └─ tax_qa.py      QAOutput：答案 + 引用 + 置信度""", caption_text="Agent 目录结构")

    K.p(doc, "这个结构有两条刻意的设计。第一条：**提示词与输出类型各自独立成文件**，不写在 Agent 类里。"
             "理由是它们改动频率不同——提示词经常调，输出 schema 很少动；分开放之后，"
             "改提示词不会碰到类型定义，diff 更干净。")
    K.p(doc, "第二条：**`outputs/` 里的每个模型都带来源标注字段**。这不是可选的装饰，"
             "而是「模型不得改数字」这条约束的落地方式——详见 10.5 节。")

    K.h(doc, 2, "10.3　只有两个 Agent，而不是七个")
    K.p(doc, "平台有七个页面，直觉上应该做七个 Agent。实际只做了两个。")
    K.table(doc, ["Agent", "类型", "职责", "是否调模型"], [
        ["`tax_calc`", "确定性 workflow", "按固定顺序调引擎，模型只生成解释", "是（仅解释环节）"],
        ["`tax_qa`", "单 Agent", "检索 + 生成，模型自己决定是否调检索工具", "是"],
    ], widths=[2.8, 3.4, 6.6, 3.2], caption_text="两个 Agent 的分工")

    K.p(doc, "**为什么不给每个功能造一个 Agent？** 因为测算步骤是固定的：先算信用、再验退税资格、"
             "最后比三条路径。这个顺序由政策逻辑决定，不由用户意图决定。"
             "让模型「自主规划」除了增加不确定性和 token 成本，没有任何收益——"
             "它可能会跳过信用计算直接答退税额，而那正是最容易错的环节。")
    K.p(doc, "反之，问答场景确实需要模型自主决定要不要检索。用户问「留抵退税要什么条件」，"
             "应该调规则检索；问「你好」，不该调。这种分支判断交给模型是合理的，"
             "因为它不涉及数值正确性。")

    K.h(doc, 2, "10.4　类型契约")
    K.p(doc, "两个 Agent 的类型签名体现了「谁负责算什么」的分工。")
    K.code(doc, """# 测算 Agent：输出结构固定，数值必须标来源
class CalcOutput(BaseModel):
    summary: str                       # 一句话结论
    credit_grade: str                  # 信用等级，抄引擎
    refundable: float                  # 可退金额，抄引擎
    best_path: str                     # 推荐路径，抄引擎
    reasoning: list[str]               # 解释理由，模型生成
    sources: dict[str, str]            # 每个数值的来源标注

# 问答 Agent：答案 + 引用 + 置信度
class QAOutput(BaseModel):
    answer: str
    citations: list[str]               # 必须给出政策文号或条款
    confidence: Literal["high", "medium", "low"]
    needs_human: bool                  # 低置信时提示转人工""", caption_text="两个输出类型的关键字段")

    K.p(doc, "`sources` 字段的取值约定是 `engine`、`rules`、`policy` 三者之一。"
             "约束不是靠提示词说「请不要编造」，而是靠**类型与校验**："
             "如果 `sources` 里出现了未声明的键，或 `refundable` 与引擎真值不一致，"
             "这次输出就被判为无效，走降级路径。")

    K.h(doc, 2, "10.5　模型不参与计算的机制保证")
    K.p(doc, "这是整个架构最重要的一条约束，值得单独成节。它的落实分三层，缺一层就形同虚设。")
    K.table(doc, ["层", "措施", "如果缺了会怎样"], [
        ["代码层", "`engine/` 目录零 LLM 依赖，连 `import openai` 都没有",
         "模型可能被用在计算路径上，幻觉直达结果"],
        ["类型层", "数值字段与引擎返回值的键一一对应，校验不一致即判无效",
         "模型可以「顺手」改一个数字而不被发现"],
        ["提示层", "prompt 里塞入真值，并明确要求「不得修改任何数字」",
         "模型可能重新算一遍，得出与引擎不同的结果"],
    ], widths=[2.2, 7.0, 6.8], caption_text="「模型不参与计算」的三层保证")

    K.p(doc, "第一层是硬约束，可以用一条命令验证：")
    K.code(doc, """grep -r "openai\\|llm\\|agent" backend/engine/
# 输出为空 —— 引擎层完全不认识「模型」这个概念""", caption_text="验证引擎层零 LLM 依赖")

    K.p(doc, "第二层是真正的把关点。校验逻辑写成：")
    K.eq(doc, r"\mathrm{valid}\left(o\right)=\mathbb{1}\left[\forall f\in\mathcal{F}_{\mathrm{num}}:\ \left|o_{f}-v_{f}\right|<\epsilon\right]")
    K.p(doc, "其中 $\\mathcal{F}_{\\mathrm{num}}$ 为输出模型中的数值字段集合，$v_{f}$ 为引擎给出的真值，"
             "$\\epsilon$ 为容差（取 $10^{-6}$，只容许序列化带来的浮点误差）。"
             "校验不通过时不重试、不修正，直接降级——因为一个会改数字的模型，重试也很难保证第二次不改。")

    K.h(doc, 2, "10.6　工具注册与三级风险")
    K.p(doc, "五个工具，当前全部是只读。风险分级先于危险操作存在，理由是**权限不能等有了危险操作再补**——"
             "补的时候往往已经在生产环境里跑了一段时间。")
    K.table(doc, ["工具", "用途", "风险级", "当前是否放行"], [
        ["`credit_evaluate`", "信用推演", "read", "直接放行"],
        ["`refund_evaluate`", "退税测算", "read", "直接放行"],
        ["`decision_simulate`", "三路径对比", "read", "直接放行"],
        ["`repair_preview`", "修复空间预览", "read", "直接放行"],
        ["`search_policy`", "规则库检索", "read", "直接放行"],
    ], widths=[4.2, 4.4, 2.0, 5.4], caption_text="工具清单与风险级别")

    K.p(doc, "权限判定的形式化表示是一个从「风险级 × 角色」到布尔值的映射：")
    K.eq(doc, r"\mathrm{allow}\left(t,r\right)=\begin{cases}\text{true}, & \mathrm{risk}\left(t\right)=\text{read} \\ \left[r=\text{owner}\right], & \mathrm{risk}\left(t\right)=\text{write} \\ \left[r=\text{admin}\right]\land\mathrm{approved}, & \mathrm{risk}\left(t\right)=\text{dangerous}\end{cases}")
    K.p(doc, "三级的设计意图是：`read` 无副作用，放行；`write` 会改数据，需要写权限；"
             "`dangerous` 不可逆（如提交申报、发起缴款），需要管理员角色**且**人工审批。"
             "当前所有工具都在第一档，但后两档的分支已经写好并有测试覆盖——"
             "这样将来加危险工具时，不需要重新设计权限模型。")

    K.h(doc, 2, "10.7　三种降级")
    K.p(doc, "模型是外部依赖，一定会失败。降级策略的核心原则是**往「少说」走，不往「编」走**。")
    K.table(doc, ["触发条件", "行为", "用户看到什么"], [
        ["未配置 API Key", "跳过模型，返回检索结果", "引擎真值 + 「当前为离线模式，仅提供规则原文」"],
        ["`provider=test`", "直接短路，不构造真实请求", "引擎真值 + 确定性摘要（避免测试模型返回 `\"a\"` 这类占位内容）"],
        ["调用抛异常", "捕获后返回引擎结果 + 错误原因", "引擎真值 + 「解释生成失败：<原因>」"],
        ["输出校验不通过", "丢弃模型输出，走确定性摘要", "引擎真值 + 模板化叙述"],
    ], widths=[3.6, 5.4, 7.0], caption_text="四种降级路径")

    K.p(doc, "注意第二行：`provider=test` 时**不构造真实请求**，而不是构造了再拦。"
             "这个细节来自一次实际的踩坑——早期版本用 Pydantic AI 的 `TestModel`，"
             "它会把每个字段填成 `\"a\"`，结果测试里到处是「结论是 a，可退 a 元」这种输出，"
             "看起来像 bug。改成直接短路之后，测试输出干净了。")

    K.h(doc, 2, "10.8　可观测：trace 与 span")
    K.p(doc, "每次引擎调用生成一个 span，记录名称、耗时、状态；一次请求的所有 span 组成一条 trace。"
             "前端「系统运行信息」里显示的 Trace ID 就是它。")
    K.code(doc, """{
  "trace_id": "b3f1c8a2e5d9",
  "spans": [
    {"name": "engine.credit",   "ms": 0.8, "status": "ok"},
    {"name": "engine.refund",   "ms": 0.3, "status": "ok"},
    {"name": "engine.decision", "ms": 1.1, "status": "ok"}
  ],
  "total_ms": 2.2
}""", caption_text="一条 trace 的结构")

    K.p(doc, "没有这个机制，出问题时你分不清是规则错、引擎错、还是模型说错。"
             "有了它，排查路径变成：先看哪个 span 状态异常，再看那个引擎的 `calculation_trace`，"
             "最后才怀疑模型。**这个顺序很重要**——大多数「AI 答错了」的抱怨，最后都定位到规则或输入，"
             "而不是模型。")

    K.h(doc, 2, "10.9　成本控制：按成本分档的端点设计")
    K.p(doc, "总览页每次刷新都会调 `decision/full`。如果这个端点走模型，一天能烧掉可观的 token。"
             "因此端点按「是否调模型」分成两档，这是接口设计层面的成本控制。")
    K.table(doc, ["档位", "端点", "是否调模型", "典型调用频次"], [
        ["免费", "`/decision/full`、`/credit/*`、`/refund/*`、`/analysis/*`", "否", "每次页面刷新"],
        ["计费", "`/decision/explain`、`/qa/ask`", "**是**", "用户主动点击"],
    ], widths=[2.0, 8.6, 2.4, 3.0], caption_text="按成本分档的端点")

    K.p(doc, "这个设计的效果可以量化。设页面日均刷新 $n_{r}$ 次、解释日均点击 $n_{e}$ 次，"
             "单次解释的 token 成本为 $c_{e}$，则日成本为：")
    K.eq(doc, r"C_{\mathrm{day}}=n_{e}\cdot c_{e}\quad\text{而不是}\quad\left(n_{r}+n_{e}\right)\cdot c_{e}")
    K.p(doc, "在典型的 $n_{r}\\approx 20n_{e}$ 的比例下，这个设计把成本压到了原来的约 1/21。"
             "更重要的是，它让「刷新页面」这个动作不再有心理成本——"
             "如果每次刷新都要等模型 3 秒，用户会不愿意刷新，产品体验会显著变差。")
    K.page_break(doc)


# =====================================================================
# 第 12 章　用户系统与数据隔离
# =====================================================================

def _chapter8(doc):
    K.start_chapter("13")
    K.h(doc, 1, "第 13 章　用户系统与数据隔离")

    K.h(doc, 2, "12.1　为什么要做登录门禁")
    K.p(doc, "最初版本是「打开就能用」，所有访问者共享一份默认档案。这带来两个问题。")
    K.p(doc, "**第一，数据会串。** 用户 A 填了自己的收入，用户 B 打开就看到 A 的数字——"
             "在税务场景里这是严重的问题，因为收入与家庭情况属于敏感信息。")
    K.p(doc, "**第二，无法积累。** 每次访问都从默认档案开始，用户填完一次、刷新一次就白填了。"
             "没有身份就没有「我的档案」这个概念，产品也就没有留存。")
    K.p(doc, "因此改成**登录后才能使用**：未登录时只渲染登录页，不发起任何业务请求。"
             "这个改动看起来是产品决策，实际是数据安全的底线。")

    K.h(doc, 2, "12.2　六张表与隔离原则")
    K.p(doc, "数据库共六张表，除 `users` 外全部带 `user_id` 外键。隔离原则是一条硬规矩："
             "**所有业务查询必须带 `user_id` 过滤，且不允许在路由里写裸查询**，"
             "统一走 repository 层的函数。")
    K.table(doc, ["表名", "作用", "关键字段", "隔离方式"], [
        ["`users`", "账号", "`id`、`username`（唯一）、`password_hash`、`is_active`", "主表"],
        ["`user_sessions`", "会话", "`token`（主键）、`user_id`、`expires_at`、`revoked`", "外键 + 索引"],
        ["`user_profiles`", "C 端个人档案", "`user_id`（主键）、收入、扣除相关 11 个字段", "**主键即 user_id**"],
        ["`deduction_records`", "已申报扣除项", "`user_id` + `item_code` 唯一索引", "联合唯一索引"],
        ["`user_actions`", "政策动作日历", "`user_id`、`action_code`、`due_date`、`status`", "外键 + 索引"],
        ["`audit_logs`", "审计日志", "`user_id`（可空）、`action`、`detail`、`ip`", "外键 + 索引"],
    ], widths=[3.2, 3.0, 6.4, 3.4], caption_text="六张业务表")

    K.p(doc, "`user_profiles` 的设计值得一提：它把 `user_id` 直接作为**主键**，而不是另设一个自增 ID。"
             "这样「一个人一份档案」在数据库层面就是强制的——想插入第二份会主键冲突，"
             "不需要靠应用层判断。同理，`deduction_records` 用 `(user_id, item_code)` 联合唯一索引，"
             "保证同一项扣除不会重复记录。")
    K.p(doc, "**用数据库约束代替应用层判断**，是这一章最重要的实现取向。"
             "因为应用层判断会被忘记——新增一个写入路径时，很容易漏掉那句 `if`。")

    K.h(doc, 2, "12.3　口令存储：scrypt")
    K.p(doc, "口令不存明文，也不存简单哈希。用 scrypt 加盐：")
    K.eq(doc, r"h=\mathrm{scrypt}\left(\mathrm{pw},\ \mathrm{salt};\ N=2^{14},\ r=8,\ p=1,\ dkLen=64\right)")
    K.p(doc, "参数含义：$N$ 为 CPU/内存成本因子，$r$ 为块大小，$p$ 为并行度，$\\mathrm{dkLen}$ 为输出长度。"
             "取 $N=2^{14}$ 意味着单次计算约需 16 MB 内存——这个值足以让 GPU 批量爆破变得不经济，"
             "又不至于让正常登录变慢（实测单次约 60 ms）。")
    K.p(doc, "为什么不用 Argon2？因为 scrypt 在 Python 标准库的 `hashlib` 里直接可用，"
             "不需要额外依赖。对一个要部署到小服务器的原型来说，少一个依赖就少一处编译失败的可能。"
             "这是工程权衡，不是安全性上的判断——Argon2id 在同等参数下确实更好。")

    K.p(doc, "校验时的比较用常量时间：")
    K.eq(doc, r"\mathrm{ok}=\mathrm{hmac.compare\_digest}\left(h_{\mathrm{stored}},\ h_{\mathrm{input}}\right)")
    K.p(doc, "普通字符串比较会在第一个不同字节处提前返回，攻击者可以通过计时差逐字节猜出哈希。"
             "`compare_digest` 无论内容如何都比完全长，消除这个侧信道。")

    K.h(doc, 2, "12.4　会话令牌：为什么不用 JWT")
    K.p(doc, "令牌是 32 字节随机数，存库，带过期时间与吊销标志。不用 JWT 的理由是**吊销**。")
    K.p(doc, "JWT 是无状态的：签发之后服务端无法让它失效，除非维护一份黑名单——"
             "而维护黑名单就等于又回到了有状态存储，白拿了无状态的好处。"
             "本项目需要「登出立即生效」和「禁用账号立即生效」两个能力，所以直接选有状态令牌。")
    K.table(doc, ["项", "实现", "说明"], [
        ["生成", "`secrets.token_hex(32)`", "64 字符十六进制，256 位熵"],
        ["存储", "`user_sessions.token` 主键", "查询即主键命中，O(1)"],
        ["有效期", "7 天", "过期后需重新登录"],
        ["吊销", "`revoked = true`", "登出即置位，立即失效"],
        ["传递", "`Authorization: Bearer <token>`", "不走 Cookie，避免 CSRF"],
    ], widths=[2.2, 6.0, 7.8], caption_text="会话令牌的实现")

    K.h(doc, 2, "12.5　隔离的三道防线")
    K.p(doc, "「用户隔离」听起来是一句话，落地要三道防线，任何一道缺失都可能泄露数据。")
    K.table(doc, ["防线", "位置", "做法", "失效后果"], [
        ["第一道", "接口鉴权", "`CurrentUser` 依赖解析 Bearer token，解析失败直接 401",
         "匿名可访问业务接口"],
        ["第二道", "查询过滤", "repository 层函数签名强制第一个参数为 `user_id`",
         "查到别人的数据"],
        ["第三道", "写入约束", "主键/唯一索引绑定 `user_id`", "覆盖别人的数据"],
    ], widths=[1.8, 2.6, 7.4, 4.2], caption_text="用户隔离的三道防线")

    K.p(doc, "第二道防线的实现方式是**让「忘记过滤」变成类型错误**：")
    K.code(doc, """# 路由层（正确写法）：user_id 必须显式传入
@router.put("/profile")
def save_profile(body: ProfileIn, user: CurrentUser, db: Session = Depends(get_db)):
    repo.upsert_profile(db, user.id, body)      # user.id 是第一个参数

# repository 层：签名里 user_id 没有默认值，漏传会直接报错
def upsert_profile(db: Session, user_id: str, body: ProfileIn): ...""", caption_text="用签名强制隔离")

    K.p(doc, "关键在于 `user_id` **没有默认值**。如果给了 `user_id: str = \"\"` 这样的默认值，"
             "漏传时会静默地查全表，事故就发生在「没报错」的那一刻。")

    K.h(doc, 2, "12.6　审计日志")
    K.p(doc, "关键动作写 `audit_logs`：注册、登录、登出、改档案、改扣除申报、执行测算。"
             "记录内容包含动作类型、明细、IP、时间。")
    K.p(doc, "审计日志的价值不在于「合规姿态」，而在于**事后能回答「这个数字是怎么来的」**。"
             "当用户投诉「我上次算出来不是这个数」，日志能还原当时的输入。"
             "没有它，只能靠用户复述，而用户复述的输入往往是错的。")

    K.h(doc, 2, "12.7　双后端数据库适配")
    K.p(doc, "同一个代码库要跑在两种环境：本地开发（持久文件系统）与 serverless（除 `/tmp` 外只读）。"
             "适配逻辑集中在一个函数里：")
    K.code(doc, """def _sqlite_path() -> Path:
    # Vercel / Lambda 的文件系统除 /tmp 外都是只读的，
    # 因此不能用项目目录存库，只能退到 /tmp（临时，冷启动后丢失）。
    is_serverless = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    if os.getenv("DATABASE_URL"):
        return ...                       # 生产：PostgreSQL / 外部库
    return Path("/tmp/app.db") if is_serverless else Path("data/app.db")""",
           caption_text="数据库路径的双后端适配")

    K.p(doc, "这个适配带来一个必须承认的后果：**在 serverless 环境下，用户数据在冷启动后会丢失**。"
             "这不是 bug，是环境限制。因此线上正式环境必须配 `DATABASE_URL` 指向外部数据库，"
             "`/tmp` 只作为「没配数据库时不至于崩」的兜底。第 19 章部署部分会给出具体配置。")

    K.note(doc, "一个曾经踩过的坑",
           "早期版本在模块导入期就执行 `mkdir backend/data`。在本地没问题，"
           "在 Vercel 上直接抛只读文件系统异常，导致整个函数 invocation 失败——"
           "表现为 500 且日志只有一行 `FUNCTION_INVOCATION_FAILED`。"
           "修法是把目录创建推迟到真正需要时，并先探测可写性。")
    K.page_break(doc)


# =====================================================================
# 第 13 章　API 设计
# =====================================================================

def _chapter9(doc):
    K.start_chapter("14")
    K.h(doc, 1, "第 14 章　API 设计")

    K.h(doc, 2, "13.1　约定")
    K.table(doc, ["项", "约定", "理由"], [
        ["前缀", "`/api/v1`", "路径版本化，破坏性变更升 v2 而不破坏旧客户端"],
        ["方法", "查询用 GET、计算用 POST", "计算请求带复杂对象，放 query string 会超长"],
        ["认证", "`Authorization: Bearer <token>`", "不走 Cookie，天然免 CSRF"],
        ["错误", "4xx 带 `detail` 字段、5xx 统一 502", "5xx 多为模型调用失败，统一语义便于前端降级"],
        ["跨域", "`CORS_ORIGINS` 逗号分隔白名单", "显式列举，不用 `*`"],
    ], widths=[2.0, 6.4, 7.6], caption_text="接口约定")

    K.h(doc, 2, "13.2　端点总表")
    K.p(doc, "共 43 个端点，分八组。带 ★ 的为调模型端点。")
    K.table(doc, ["组", "方法与路径", "说明", "认证"], [
        ["系统", "GET `/health`、`/meta`、`/tools`、`/rules/summary`", "健康检查、版本、工具清单、规则元信息", "免"],
        ["认证", "POST `/auth/register`、`/auth/login`、`/auth/logout`；GET `/auth/me`", "注册、登录、登出、当前用户", "部分"],
        ["信用", "POST `/credit/evaluate`、`/credit/repair-preview`", "信用推演、修复空间", "需"],
        ["退税", "POST `/refund/evaluate`", "退税测算", "需"],
        ["决策", "POST `/decision/simulate`、`/decision/full`、`/decision/explain` ★", "三路径、全链路、带解释", "需"],
        ["分析", "GET `/analysis/pci`、`/validation`、`/ratings`、`/audit`、`/graph`、`/funnel/scenarios`、`/funnel/{key}`；"
                 "POST `/analysis/pci/analyze`、`/plan`、`/compare-pay-days`", "PCI、效度、审计、图谱、漏斗、时点决策", "需"],
        ["经济学", "GET `/econ/laffer`、`/econ/adoption`、`/econ/salience`；"
                 "POST `/econ/compliance-cycle`、`/econ/refund-pv`、`/econ/fiscal-drag`、`/econ/complexity-fee`",
         "六条经济学曲线，全部确定性计算，返回文献依据与适用边界", "需"],
        ["C 端", "GET/PUT `/me/profile`、GET `/me/deduction-check`、`/me/pension`、`/me/timeline`、"
                 "`/me/declarations`、`/me/actions`；POST `/me/bonus`、`/me/settlement`、`/me/key-group`", "个人档案与八个测算", "需"],
        ["问答", "POST `/qa/ask` ★", "政策问答", "需"],
        ["用工", "POST `/employer/disability-fund`、`/employer/capital-deadline`", "残保金、注册资本倒计时", "需"],
    ], widths=[1.6, 8.6, 4.2, 1.6], caption_text="端点分组")

    K.h(doc, 2, "13.3　错误语义")
    K.p(doc, "错误处理有一个容易做错的地方：把模型调用失败也返回 500。这会误导前端——"
             "500 通常意味着「服务器挂了」，前端会整体报错；而模型失败其实只是「解释生成不了」，"
             "引擎结果仍然有效。因此统一返回 502（网关类错误），并在 `detail` 里说明原因：")
    K.code(doc, """{ "detail": "解释生成失败：模型调用超时，已返回引擎结果" }""",
           caption_text="模型失败时的响应体")

    K.p(doc, "对应地，前端拿到 502 时不显示红色错误，只显示一行灰色提示并把引擎结果照常渲染。"
             "**错误处理的粒度要与语义对齐，而不是与 HTTP 状态码对齐。**")
    K.page_break(doc)


# =====================================================================
# 第 14 章　前端工程
# =====================================================================

def _chapter10(doc):
    K.start_chapter("15")
    K.h(doc, 1, "第 15 章　前端工程")

    K.h(doc, 2, "14.1　设计令牌与主题")
    K.p(doc, "样式不引 Tailwind，改用原生 CSS 加设计令牌。令牌集中在 `:root`，改主题只改一处。")
    K.table(doc, ["令牌", "值", "用途"], [
        ["`--ink`", "`hsl(160 8% 16%)`", "正文墨色"],
        ["`--ink-muted`", "`hsl(160 6% 42%)`", "次要文字"],
        ["`--accent`", "`hsl(160 32% 28%)`", "主色（深墨绿）"],
        ["`--surface`", "`hsl(30 17% 98%)`", "暖白底"],
        ["`--radius`", "`24px`", "大圆角，统一的柔和感"],
        ["`--ease`", "`cubic-bezier(.22,.61,.36,1)`", "全局缓动曲线"],
    ], widths=[3.0, 6.0, 6.8], caption_text="核心设计令牌")

    K.p(doc, "不引 Tailwind 的理由是：这个项目的页面数不多（9 个），但视觉要求具体（大圆角、暖白底、"
             "克制的动效）。用工具类拼出来的样式会散落在 JSX 里，改一个间距要翻五个文件；"
             "用令牌加语义类名，改一个值只改 `:root` 一行。")

    K.h(doc, 2, "14.2　九个页面与数据流")
    K.table(doc, ["页面", "核心内容", "数据来源"], [
        ["总览", "信用 → 退税 → 路径三段结论", "`/decision/full`"],
        ["政策长廊", "12 份政策海报，横向滚动", "本地 `policies.ts`"],
        ["模型工作台", "M1/M2/M3 + 效度 + 审计 + 图谱", "`/analysis/*`"],
        ["联合决策", "表单 + 三路径对比 + 叙事", "`/decision/full`"],
        ["信用体检", "扣分明细 + 修复空间", "`/credit/*`"],
        ["退税测算", "五项校验 + 计算轨迹", "`/refund/*`"],
        ["经济学工作台", "六条曲线 + 参数滑杆 + 文献标注", "`/econ/*`"],
        ["政策问答", "检索 + 结构化回答", "`/qa/ask`"],
        ["政策解读", "原文截图 + 要点 + 平台对应功能", "本地 `policies.ts` + 官方外链"],
    ], widths=[2.8, 6.0, 7.0], caption_text="九个页面入口（另有政策解读详情页）")

    K.h(doc, 2, "14.3　首页轮播：用真实截图讲政策")
    K.p(doc, "首页顶部是堆叠轮播：中间一张实卡，左右各一张压成「纸背」。"
             "卡片配图不是生成的示意图，而是用无头浏览器抓取的官方政策页面首屏，"
             "脚本在 `scripts/capture_policy_shots.py`，可重跑复现。")
    K.p(doc, "交互上有三条约定：点中间卡片进入解读页；点左右侧卡片只切换焦点，不跳转，避免误触；"
             "鼠标悬停暂停自动轮播。正面卡片用不透明底色加双层投影压住两侧，"
             "两侧盖暖白纱并降饱和，确保主卡文字不被背景文字穿插。")
    K.p(doc, "配图统一裁成 4:3、720×540、JPEG q78，单张 34–68 KB。"
             "页脚注明「配图为政策原文页面的真实截图」，并给出官方原文链接，"
             "避免把截图当成权威文本引用。")
    K.note(doc, "为什么不用生成图",
           "生成的政策「图片」看起来更像宣传物料，但它不承载任何可核验信息。"
           "用真实页面截图，用户能一眼看出这是哪份文件、哪个网站发布的；"
           "需要引用时点一下就到原文。这是可信度问题，不是审美问题。")

    K.h(doc, 2, "14.4　空档案与建档门禁")
    K.p(doc, "新注册用户没有任何数据时，平台不渲染任何测算结果，而是显示一张建档引导卡。"
             "原因很直接：空档案算出来的数字没有意义，把它显示出来等于让用户把平台的默认假设当成自己的事实。")
    K.p(doc, "配套的三条实现：总览、信用体检、退税测算三个页面在档案为空时统一走引导页；"
             "决策页在空档案下点「推演」会被拦截并给出提示；"
             "档案按用户存在 `localStorage`（键为 `tca_profile_{userId}`），刷新不丢、换号不串。")
    K.p(doc, "**平台不提供示例数据。** 早期版本曾在默认档案里放一整套「示例制造企业」"
             "（1000 万留抵、50 万社保欠缴、三条扣分），结果新用户一进来看到的全是别人家的数字。"
             "该默认值已彻底移除，演示档案函数也已删除，不留后门。")

    K.p(doc, "页面之间不共享复杂状态，因此没有引入 Redux 之类的状态管理库。"
             "唯一的全局状态是「当前用户」，用 React Context 存，登录态变化时整体重渲染。")

    K.h(doc, 2, "14.3　动效系统")
    K.p(doc, "自研动效库 21 项、1,187 行，无第三方动画库。三类动效：入场、滚动、交互反馈。")
    K.table(doc, ["分类", "动效", "实现要点"], [
        ["手感", "缓动、弹簧", "统一 `--ease`，弹簧用解析解而非物理模拟"],
        ["首屏入场", "基础款、按行、交错、模糊、揭示、流光", "`stagger` 用 `animation-delay` 递推"],
        ["首屏文字", "按字符、乱码、变形、打字机", "字符级拆分，乱码用随机字符替换后逐位定格"],
        ["滚动", "平滑、滚动触发、视差", "`IntersectionObserver` + `transform`"],
        ["做工", "固定叙事、滚动缩放、图片序列", "`position: sticky` + 进度映射"],
        ["其他", "横向滚动、吸附、跑马灯", "CSS `scroll-snap`"],
    ], widths=[2.4, 7.4, 6.2], caption_text="21 项动效的分类")

    K.p(doc, "三条工程约束决定了这些动效能跑在低端机上：")
    K.numbered(doc, [
        "**只动 `transform` / `opacity` / `filter` / `clip-path`。** 这四个属性可以由合成器处理，"
        "不触发布局重排与重绘。动 `width`、`top`、`margin` 会让每一帧都走一遍 layout，中端手机上必掉帧。",
        "**`useInView` 首帧先同步测位置。** `IntersectionObserver` 的回调是异步的，"
        "首屏元素在回调触发前是「未进入视口」状态，如果此时把 `opacity` 设为 0，用户会看到内容空白。"
        "修法是首帧用 `getBoundingClientRect` 同步判断一次。",
        "**`?still=1` 关闭全部动效。** 截图、打印、自动化测试都走这个开关；"
        "同时 `prefers-reduced-motion` 下所有时长降为 1ms。前者是为了工具，后者是为了人。",
    ])

    K.h(doc, 2, "14.4　可视化的三个坑")
    K.p(doc, "三个问题都是「画出来之后才发现的」，记在这里以免重复踩。")
    K.table(doc, ["问题", "现象", "修法"], [
        ["净收益曲线是平的", "退税额 950 万元 vs 资金成本几千元，差两个数量级",
         "改画「相对最优日的损失」$\\Delta\\left(t\\right)$"],
        ["y 轴标签溢出画布", "长数字标签被裁掉", "去掉刻度，只保留关键数据点标注"],
        ["range 滑块与数值不同步", "拖动后显示值滞后一帧", "改用按钮组（0 / 0.3 / 0.6）"],
    ], widths=[3.6, 6.4, 6.0], caption_text="可视化踩坑与修法")

    K.h(doc, 2, "14.5　登录门禁与首屏")
    K.p(doc, "应用启动时先检查本地令牌是否有效（调 `/auth/me`），过程中显示启动屏。"
             "未登录时只渲染登录页，**不发起任何业务请求**。")
    K.code(doc, """if (booting) return <BootScreen />;        // 校验令牌中
if (!user)    return <Login onDone={setUser} />; // 未登录 → 登录页
return <AppShell user={user} />;               // 已登录 → 主应用""",
           caption_text="三态渲染")

    K.p(doc, "登录页采用左右分栏：左侧 56% 是财政主题背景图加品牌语「把政策算清楚」，"
             "右侧是表单。左侧放三个数字（29 份政策 / 882 条要素 / 3 个模型）——"
             "这是用具体数字代替形容词的做法，比「强大、智能、专业」有效。")
    K.page_break(doc)


# =====================================================================
# 第 15 章　测试与评测
# =====================================================================

def _chapter11(doc):
    K.start_chapter("16")
    K.h(doc, 1, "第 16 章　测试与评测")

    K.h(doc, 2, "16.1　205 项测试的分布")
    K.p(doc, "测试从 v1.2 的 72 项增至 **205 项**，分布在 21 个文件里。"
             "新增部分主要是本轮的方法论模块——每个新口径都配了回归，"
             "因为「改了引擎但没改测试」正是最容易悄悄引入错误的地方。")
    K.table(doc, ["文件", "项数", "覆盖对象"], [
        ["`test_pipeline.py`", "24", "数值归一化、条款切分、要素抽取、质量校验"],
        ["`test_engine.py`", "18", "信用、退税、路径对比、修复预览、空档案与住房扣除"],
        ["`test_rule_compiler.py`", "14", "规则编译、AST 白名单、校验和、生效区间"],
        ["`test_models.py`", "14", "PCI 七指标、分级、漏斗"],
        ["`test_time_window.py`", "13", "月份平移、窗口判定、缺失日期回退"],
        ["`test_ocr_parse.py`", "10", "OCR 文本抽字段"],
        ["`test_econ.py`", "10", "六条曲线的结构性质、量纲与边界标注"],
        ["`test_content_modules.py`", "10", "时间线、图谱、备查材料"],
        ["`test_policy_funnel_bayes.py`", "9", "分层 Beta、精度汇聚、敏感性"],
        ["`test_audit_chain.py`", "9", "哈希链完整性、篡改检测、PROV 导出"],
        ["`test_refund_window.py`", "8", "时间窗下的退税资格"],
        ["`test_plan.py`", "8", "时点决策的两个结论与边界"],
        ["`test_decision_robust.py`", "8", "三目标、不可执行路径、权重归一"],
        ["`test_repair_tiers.py`", "7", "修复档位规则库驱动"],
        ["`test_repair_planner.py`", "7", "组合枚举、预算约束、成本缺失告警"],
        ["`test_pci_v2.py`", "7", "BT 拟合、固定映射、区间不退化"],
        ["`test_household.py`", "7", "家庭分配、年终奖、bonus_owner 校验"],
        ["`test_employer.py`", "7", "残保金与注册资本倒计时"],
        ["`test_policy_watch.py`", "6", "语料指纹与基线确认"],
        ["`test_credit_impact.py`", "6", "修复档位换算"],
        ["`test_db_url.py`", "3", "数据库 URL 解析与兜底"],
        ["合计", "**205**", "全部通过，耗时 4.7 秒"],
    ], widths=[5.6, 1.6, 8.6], caption_text="测试分布", align_right={1})

    K.h(doc, 3, "16.1.1　五个必须显式构造的边界情形")
    K.p(doc, "有些错误只在特定输入下暴露，普通用例走不到。本轮刻意补了五条：")
    K.table(doc, ["情形", "若不构造会怎样", "对应测试"], [
        ["`/audit/status` 是否返回路径", "服务器目录结构泄露到前端（真实发生过）", "`test_status_does_not_expose_server_path`"],
        ["不可执行路径参与推荐", "推荐一条根本无法申请的路径", "`test_decision_robust` 的不可行用例"],
        ["年终奖为 0 时的 savings", "把「单独计税的差额」误判为算法错误", "`test_household` 的零年终奖用例"],
        ["十年前的处罚", "永久阻断资格（真实缺陷）", "`test_time_window` / `test_refund_window`"],
        ["`bonus_owner` 越界", "静默把年终奖算给不存在的成员", "`test_household` 的 validator 用例"],
    ], widths=[4.6, 6.6, 4.6], caption_text="显式构造的边界情形")
    K.p(doc, "第一条尤其值得记住：**它是用户发现后才补的测试。**"
             "这提醒一件事——安全类问题的测试往往是在事故之后才写出来，"
             "所以更好的做法是「每个对外接口都问一遍：它会泄露什么」。")

    K.h(doc, 2, "15.2　测试设计原则：断言「可复算」而不是「等于某个数」")
    K.p(doc, "引擎测试里最值得说的一条经验：**不要断言「得分等于 71」，要断言「得分等于按公式算出的值」。**")
    K.p(doc, "前者的问题是一改规则就红，而红的时候你不知道是规则改对了还是代码写错了。"
             "后者把公式本身写进测试，规则变了公式跟着变，测试仍然有意义。")
    K.code(doc, """# 不推荐：硬编码期望值
assert result.final_score == 71

# 推荐：把公式写进断言
expected = min(100, max(0, 100 - (2 * 3 + 5 * 4 + 3 * 1)))
assert result.final_score == expected""", caption_text="两种断言方式")

    K.p(doc, "这个原则也适用于数值归一化：测试不写「十万等于 100000」，"
             "而写「对同一批用例，归一化后再反解应能还原原值」——性质测试而非样例测试。")

    K.h(doc, 2, "15.3　20 条问答评测集")
    K.p(doc, "引擎有单测，但「问答答得好不好」没法单测。因此建了 20 条 golden set，"
             "覆盖四个类别，每条标注关键词、是否必须引用、期望难度。")
    K.table(doc, ["指标", "定义", "实测值"], [
        ["通过率", "关键词命中率不低于阈值的用例占比", "**55%**"],
        ["引用率", "回答中给出政策文号或条款的用例占比", "85%"],
        ["接地率", "回答中的数值能在引擎结果里找到出处的用例占比", "**100%**"],
        ["用例数", "—", "20"],
    ], widths=[2.6, 8.6, 4.6], caption_text="问答评测结果", align_right={2})

    K.p(doc, "三个指标的形式化定义如下。设第 $i$ 条用例的关键词组为 $K_{i}$，回答文本为 $a_{i}$：")
    K.eq(doc, r"\mathrm{hit}\left(i\right)=\frac{\left|\left\{w\in K_{i}:w\subseteq a_{i}\right\}\right|}{\left|K_{i}\right|}")
    K.p(doc, "关键词命中率超过阈值 $\\theta$ 即判通过：")
    K.eq(doc, r"\mathrm{pass}\left(i\right)=\mathbb{1}\left[\mathrm{hit}\left(i\right)\ge\theta\right],\quad \mathrm{passrate}=\frac{1}{n}\sum_{i=1}^{n}\mathrm{pass}\left(i\right)")
    K.p(doc, "接地率衡量「有没有编数字」，定义为回答中的每个数值都能在引擎结果中找到来源：")
    K.eq(doc, r"\mathrm{grounded}\left(i\right)=\prod_{v\in\mathrm{num}\left(a_{i}\right)}\mathbb{1}\left[\exists\,e\in E_{i}:\ \left|v-e\right|<\epsilon\right]")

    K.p(doc, "**接地率 100% 是这套架构最有力的证据。** 它说明模型确实没有编造数字——"
             "所有数值都能回溯到引擎输出。这个指标比通过率更能说明架构的有效性："
             "通过率 55% 反映的是「表述还不够准」，而接地率 100% 反映的是「数值从不失守」。")
    K.p(doc, "通过率 55% 这个数字不好看，但它的来源是清晰的：20 条里有 9 条没过，"
             "其中多数是「关键词没覆盖到」而不是「答错了」。这个诊断很重要——"
             "如果是答错，说明模型有问题；如果是关键词没覆盖，说明评测集的判据太机械。")

    K.h(doc, 2, "15.4　评测暴露的四个真 bug")
    K.p(doc, "建评测集最大的收获不是那个 55%，而是它揪出了四个平时测不出来的 bug。")
    K.table(doc, ["现象", "根因", "修法"], [
        ["「十万」被算成 10010", "「万」被当成普通位值单位", "改为分段符，整体乘一万"],
        ["「两千」被算成 1000", "「两」不在数字映射表", "补映射到 2"],
        ["「一万元」丢失单位", "正则贪婪吞掉「万」", "改非贪婪并排除单位字"],
        ["嵌套深度恒为 1", "用中位数，多数句子结构简单", "改用 75 分位"],
    ], widths=[5.0, 5.4, 5.6], caption_text="评测暴露的四个 bug")

    K.p(doc, "这四个 bug 有一个共同点：**它们都不会抛异常，只会安静地算出错误的数。**"
             "这正是评测集存在的意义——单测只能验证「我想到的情况」，"
             "评测集能暴露「我没想到的情况」。")

    K.h(doc, 2, "15.5　没做的：Agent 端到端评测")
    K.p(doc, "72 项测试全是引擎与管道测试，没有 Agent 的端到端评测。这意味着一个真实的风险："
             "**改了 prompt 之后，回答质量有没有下降，无法判断。**")
    K.p(doc, "补这个缺口需要人工标注一批「好回答」作为参照，成本较高。当前的替代做法是"
             "「接地率 100%」这个硬指标——它能守住数值不失守这条底线，"
             "但守不住「表述是否清楚」这一层。这一点在第 18 章会作为明确缺口列出。")
    K.page_break(doc)
