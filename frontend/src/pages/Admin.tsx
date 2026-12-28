import ForumReview from "./ForumReview";
import Studio, {type Profile} from "./Studio";
import {studio} from "../api";
import AdminOps from "./AdminOps";
/**
 * 管理后台（/admin）。
 *
 * 独立于普通用户登录：管理员 token 存 `tca_admin_token`，普通用户 token
 * 不会被带到 /admin 接口；后端还会再校验 `User.is_admin`。
 *
 * 数据面：总览 → 用户列表（搜索）→ 单用户详情（档案/扣除/家庭/快照/问答/审计）
 * → 停用/启用/删除。删除前必须二次确认，管理员账号不出现在列表里。
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errText, getAdminToken, setAdminToken } from "../api";
import type { AdminOverview, AdminUsageOverview, AdminUserDetail, AdminUserSummary } from "../types";

type AdminInfo = { id: string; username: string; display_name: string };

const fmt = (value: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("zh-CN", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
};

const money = (value: number) => `¥${Math.round(value).toLocaleString("zh-CN")}`;

function isAuthError(error: unknown): boolean {
  return typeof error === "object" && error !== null && "status" in error && (error as { status: number }).status === 401;
}

export default function Admin() {
  const [view,setView]=useState<"users"|"usage"|"ops"|"chat">("chat");
  const [profile,setProfile]=useState<Profile|null>(null);
  const [filter,setFilter]=useState("");
  const [token, setToken] = useState(getAdminToken());
  const [admin, setAdmin] = useState<AdminInfo | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [usage, setUsage] = useState<AdminUsageOverview | null>(null);
  const [users, setUsers] = useState<AdminUserSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<AdminUserDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pointDelta, setPointDelta] = useState("");
  const [pointReason, setPointReason] = useState("");
  const [pointBusy, setPointBusy] = useState(false);
  const [pointError, setPointError] = useState("");
  const [pointNotice, setPointNotice] = useState("");

  const clearAuth = useCallback(() => {
    setAdminToken("");
    setToken("");
    setAdmin(null);
    setOverview(null);
    setUsage(null);
    setUsers([]);
    setView("chat");setProfile(null);setQuery("");
    setSelected(null);
    setPointError("");
    setPointNotice("");
  }, []);

  const loadUsers = useCallback(async (q = "") => {
    const data = await api.adminUsers(q, 100, 0);
    setFilter(q);
    setUsers(data.items);
    setTotal(data.total);
  }, []);

  const loadAll = useCallback(
    async (q = "") => {
      setLoading(true);
      setError("");
      try {
        const p=await studio<Profile>("me");
        setProfile(p);setAdmin(p);
        const users=view==="users"&&p.rights.includes("users");
        const [head, list, usageData] = await Promise.all([
          users?api.adminOverview():null,
          users?api.adminUsers(q, 100, 0):{items:[],total:0},
          view==="usage"&&p.rights.includes("usage")?api.adminUsage():null,
        ]);
        setOverview(head);
        setFilter(q);
        setUsers(list.items);
        setTotal(list.total);
        setUsage(usageData);
      } catch (e) {
        if (isAuthError(e)) clearAuth();
        else setError(errText(e));
      } finally {
        setLoading(false);
      }
    },
    [clearAuth,view],
  );

  useEffect(() => {
    if (token) void loadAll("");
  }, [token, loadAll]);

  const login = async () => {
    setError("");
    if (!username.trim() || !password) {
      setError("请填写管理员账号和密码");
      return;
    }
    setLoading(true);
    try {
      const res = await api.adminLogin(username.trim(), password);
      setAdminToken(res.token);
      setToken(res.token);
      setAdmin(res.admin);
      setPassword("");
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try {
      await api.adminLogout();
    } catch {
      /* token 可能已失效，本地清掉即可 */
    }
    clearAuth();
  };

  const search = async () => {
    setError("");
    setSelected(null);
    await loadAll(query.trim());
  };

  const openUser = async (id: string) => {
    setDetailLoading(true);
    setError("");
    setPointError("");
    setPointNotice("");
    try {
      setSelected(await api.adminUser(id));
    } catch (e) {
      if (isAuthError(e)) clearAuth();
      else setError(errText(e));
    } finally {
      setDetailLoading(false);
    }
  };

  const moreUsers = async () => {
    setLoading(true);
    try {
      const data = await api.adminUsers(filter,100,users.length);
      setUsers(prev=>[...prev,...data.items]);
      setTotal(data.total);
    } catch(e) {setError(errText(e));}
    finally {setLoading(false);}
  };

  const revoke = async (user: AdminUserDetail) => {
    if(!confirm("让「"+user.username+"」在所有设备退出登录？账号将保持原状态。"))return;
    try {
      const result=await api.adminRevoke(user.id);
      setNotice("已撤销 "+result.count+" 个会话");
      setSelected(await api.adminUser(user.id));
    }catch(e){setError(errText(e));}
  };

  const setActive = async (user: AdminUserSummary, active: boolean) => {
    if (!confirm(`确定${active ? "启用" : "停用"}用户「${user.username}」吗？`)) return;
    try {
      await api.adminSetActive(user.id, active);
      setNotice(`已${active ? "启用" : "停用"} ${user.username}`);
      await loadUsers(query.trim());
      if (selected?.id === user.id) setSelected(await api.adminUser(user.id));
    } catch (e) {
      setError(errText(e));
    }
  };

  const removeUser = async (user: AdminUserSummary) => {
    if (!confirm(`确定删除用户「${user.username}」吗？\n\n会同时删除该账号的档案、扣除、家庭数据、问答、快照、会话与验证码，且不可恢复。`)) {
      return;
    }
    try {
      await api.adminDeleteUser(user.id);
      setNotice(`已删除用户 ${user.username}`);
      setSelected(null);
      await loadAll(query.trim());
    } catch (e) {
      setError(errText(e));
    }
  };

  const adjustPoints = async () => {
    if (!selected) return;
    setPointError("");
    setPointNotice("");
    const delta = Number.parseInt(pointDelta, 10);
    if (!Number.isFinite(delta) || delta === 0) {
      setPointError("请输入非零整数：正数加分，负数扣分");
      return;
    }
    if (!pointReason.trim()) {
      setPointError("请填写调整原因，方便后续对账");
      return;
    }
    setPointBusy(true);
    try {
      const res = await api.adminAdjustPoints(selected.id, delta, pointReason.trim());
      setPointNotice(`已${delta > 0 ? "增加" : "扣除"} ${Math.abs(delta)} 积分，当前余额 ${res.balance}`);
      setPointDelta("");
      setPointReason("");
      setSelected(await api.adminUser(selected.id));
      await loadUsers(query.trim());
    } catch (e) {
      setPointError(errText(e));
    } finally {
      setPointBusy(false);
    }
  };

  const metrics = useMemo(() => {
    if (!overview) return [];
    return [
      { label: "用户总数", value: overview.users.total, sub: `近 7 天 +${overview.users.new_7d}` },
      { label: "启用用户", value: overview.users.active, sub: `已绑邮箱 ${overview.users.with_email}` },
      { label: "活跃会话", value: overview.sessions_active, sub: "未撤销的登录 token" },
      { label: "已填档案", value: overview.profiles_filled, sub: "有任意业务字段" },
      { label: "测算快照", value: overview.snapshots, sub: "月度/年度报表数据源" },
      { label: "问答消息", value: overview.qa_messages, sub: `${overview.qa_sessions} 个会话 · ${overview.qa_notes} 条笔记` },
      { label: "审计日志", value: overview.audit_logs, sub: "登录/注册/管理动作" },
      { label: "数据库", value: `${(overview.db_bytes / 1024).toFixed(0)} KB`, sub: "SQLite 单文件" },
    ];
  }, [overview]);

  if (!token) {
    return (
      <main className="admin-page">
        <div className="admin-gate card">
          <div className="admin-gate-brand">
            <img src="/logo.svg" alt="" />
            <div>
              <strong>税无遗策 · 管理后台</strong>
              <span>仅管理员可访问</span>
            </div>
          </div>
          <label className="field">
            <span>管理员账号</span>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="管理员用户名"
              autoComplete="username"
              onKeyDown={(e) => e.key === "Enter" && login()}
            />
          </label>
          <label className="field">
            <span>密码</span>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="管理员密码"
              autoComplete="current-password"
              onKeyDown={(e) => e.key === "Enter" && login()}
            />
          </label>
          {error ? <div className="callout bad">{error}</div> : null}
          <button className="btn" onClick={login} disabled={loading} style={{ width: "100%" }}>
            {loading ? "验证中…" : "登录后台"}
          </button>
          <a className="admin-back" href="/">
            ← 返回前台
          </a>
        </div>
      </main>
    );
  }

  if(!profile)return <main className="admin-page">{error||"正在连接工作台…"} <button className="btn" onClick={logout}>退出</button></main>;
  if(view==="chat")return <Studio profile={profile} go={setView} logout={logout}/>;
  return (
    <main className="admin-page">
      <header className="admin-top">
        <div className="admin-top-brand">
          <img src="/logo.svg" alt="" />
          <div>
            <strong>税无遗策</strong>
            <span>管理后台</span>
          </div>
        </div>
        <div className="admin-top-actions">
          {admin ? <span className="muted">{admin.display_name}（{admin.username}）</span> : null}
          <a className="btn btn-ghost" href="/">返回前台</a>
          <button className="btn btn-ghost" onClick={logout}>退出</button>
        </div>
      </header>
      <nav className="admin-tabs" aria-label="后台功能">
        {(["chat","users","usage","ops"] as const).map((id,i)=>(id==="chat"||id==="ops"||profile.rights.includes(id))&&<button key={id} aria-pressed={view===id}
          onClick={()=>{setView(id);setNotice("");setError("");}}>
          {["AI 对话","用户管理","用量分析","运维中心"][i]}
        </button>)}
      </nav>

      {error ? <div className="callout bad admin-alert">{error}</div> : null}
      {notice ? <div className="callout good admin-alert">{notice}</div> : null}

      {view==="ops" ? <AdminOps/> : <>
      {view==="users" && profile.rights.includes("users") && <ForumReview/>}
      <section className="admin-metrics">
        {metrics.map((item) => (
          <div className="card admin-metric" key={item.label}>
            <div className="metric-label">{item.label}</div>
            <strong>{item.value}</strong>
            <span>{item.sub}</span>
          </div>
        ))}
      </section>

      {view==="usage" ? <section className="card admin-section">
        <div className="admin-section-head">
          <div>
            <div className="card-title">API 用量<small>大模型 / 邮件 / 短信</small></div>
            <p className="muted">看的是资源消耗与真实问答数据，不是业务审计日志。</p>
          </div>
          <button className="btn btn-ghost" onClick={() => void loadAll(query.trim())} disabled={loading}>
            刷新
          </button>
        </div>

        <div className="admin-metrics">
          {[
            { label: "LLM 问答调用", value: usage?.by_kind?.llm_qa?.calls ?? 0, sub: "真实提问次数" },
            { label: "LLM 测算调用", value: usage?.by_kind?.llm_calc?.calls ?? 0, sub: "企业测算解释" },
            { label: "日报分析", value: usage?.by_kind?.llm_daily?.calls ?? 0, sub: "费用估算 ¥" + (usage?.by_kind?.llm_daily?.cost_cny ?? 0).toFixed(4) },
            { label: "LLM 成本", value: `¥${((usage?.by_kind?.llm_qa?.cost_cny ?? 0) + (usage?.by_kind?.llm_calc?.cost_cny ?? 0) + (usage?.by_kind?.llm_daily?.cost_cny ?? 0)).toFixed(2)}`, sub: "按 tokens 估算" },
            { label: "邮件发送", value: usage?.by_kind?.email?.calls ?? 0, sub: "验证码与通知" },
            { label: "短信发送", value: usage?.by_kind?.sms?.calls ?? 0, sub: "验证码登录" },
          ].map((item) => (
            <div className="card admin-metric" key={item.label}>
              <div className="metric-label">{item.label}</div>
              <strong>{item.value}</strong>
              <span>{item.sub}</span>
            </div>
          ))}
        </div>

        <div className="admin-table-wrap">
          <table className="tbl admin-table">
            <thead>
              <tr>
                <th>时间</th>
                <th>类型</th>
                <th>模型 / 通道</th>
                <th>状态</th>
                <th className="num">Tokens</th>
                <th className="num">成本</th>
                <th>问题 / 摘要</th>
              </tr>
            </thead>
            <tbody>
              {usage?.recent?.map((item) => (
                <tr key={item.id}>
                  <td className="muted">{fmt(item.created_at)}</td>
                  <td>{item.kind}</td>
                  <td className="muted">{item.model || item.provider || "—"}</td>
                  <td>
                    <span className={item.status === "success" ? "badge good" : "badge bad"}>
                      {item.status === "success" ? "成功" : "失败"}
                    </span>
                  </td>
                  <td className="num muted">{item.tokens_in} / {item.tokens_out}</td>
                  <td className="num muted">¥{item.cost_cny.toFixed(4)}</td>
                  <td>
                    <div>{item.question || item.answer_summary || "—"}</div>
                    {item.error ? <div className="muted">{item.error}</div> : null}
                  </td>
                </tr>
              ))}
              {!usage?.recent?.length ? (
                <tr>
                  <td colSpan={7} className="admin-empty">还没有外部 API 调用记录</td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </section> : <>

      <section className="card admin-section">
        <div className="admin-section-head">
          <div>
            <div className="card-title">用户数据<small>共 {total} 个账号</small></div>
            <p className="muted">列表只显示脱敏联系方式；点用户行看完整档案、问答、快照与审计。</p>
          </div>
          <div className="admin-search">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="搜用户名 / 显示名 / 邮箱 / 手机"
              onKeyDown={(e) => e.key === "Enter" && search()}
            />
            <button className="btn" onClick={search} disabled={loading}>
              {loading ? "查询中…" : "搜索"}
            </button>
          </div>
        </div>

        <div className="admin-table-wrap">
          <table className="tbl admin-table">
            <thead>
              <tr>
                <th>用户</th>
                <th>联系方式</th>
                <th>档案</th>
                <th>数据量</th>
                <th>注册 / 最近登录</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr
                  key={user.id}
                  className={selected?.id === user.id ? "on" : ""}
                  onClick={() => void openUser(user.id)}
                >
                  <td>
                    <strong>{user.username}</strong>
                    <div className="muted">{user.display_name || "—"}</div>
                  </td>
                  <td>
                    <div>{user.email || "未绑邮箱"}{user.email_verified ? <span className="badge good">已验证</span> : null}</div>
                    <div className="muted">{user.phone || "未绑手机"}</div>
                  </td>
                  <td>{user.profile_filled ? <span className="badge good">已填</span> : <span className="badge">空</span>}</td>
                  <td className="muted">
                    {user.counts.qa_sessions} 会话 · {user.counts.snapshots} 快照 · {user.counts.deductions} 扣除
                    <div>积分 {user.points_balance}</div>
                  </td>
                  <td className="muted">
                    <div>{fmt(user.created_at)}</div>
                    <div>登录 {fmt(user.last_login_at)}</div>
                  </td>
                  <td>
                    <span className={user.is_active ? "badge good" : "badge bad"}>
                      {user.is_active ? "启用" : "停用"}
                    </span>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className="admin-row-actions">
                      <button className="btn btn-ghost admin-mini" onClick={() => void setActive(user, !user.is_active)}>
                        {user.is_active ? "停用" : "启用"}
                      </button>
                      <button className="btn btn-ghost admin-mini danger" onClick={() => void removeUser(user)}>
                        删除
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {users.length === 0 && !loading ? (
                <tr>
                  <td colSpan={7} className="admin-empty">没有匹配的用户</td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
        {users.length<total && <button className="btn btn-ghost" disabled={loading} onClick={moreUsers}>加载更多（{users.length} / {total}）</button>}
      </section>

      {detailLoading ? <div className="card admin-section"><span className="loading">正在加载用户详情…</span></div> : null}

      {selected ? (
        <section className="card admin-section admin-detail">
          <div className="admin-section-head">
            <div>
              <div className="card-title">
                {selected.username}
                <span className={selected.is_active ? "badge good" : "badge bad"}>
                  {selected.is_active ? "启用" : "停用"}
                </span>
                <small>{selected.id}</small>
              </div>
              <p className="muted">
                注册 {fmt(selected.created_at)} · 最近登录 {fmt(selected.last_login_at)} · 最近 IP {selected.last_ip || "—"}
              </p>
            </div>
            <button className="btn btn-ghost" onClick={()=>revoke(selected)}>退出所有设备</button>
            <button className="btn btn-ghost" onClick={() => setSelected(null)}>关闭详情</button>
          </div>

          <div className="admin-detail-grid">
            <div>
              <h3>联系方式</h3>
              <dl className="admin-kv">
                <dt>邮箱</dt><dd>{selected.email || "—"}{selected.email_verified ? "（已验证）" : ""}</dd>
                <dt>手机</dt><dd>{selected.phone || "—"}</dd>
                <dt>显示名</dt><dd>{selected.display_name || "—"}</dd>
              </dl>

              <h3>个人档案</h3>
              {selected.profile ? (
                <dl className="admin-kv">
                  <dt>年综合所得</dt><dd>{money(selected.profile.annual_income)}</dd>
                  <dt>三险一金</dt><dd>{money(selected.profile.social_insurance)}</dd>
                  <dt>城市档位</dt><dd>{selected.profile.city_tier}</dd>
                  <dt>子女 / 在读 / 老人</dt>
                  <dd>{selected.profile.children_count} / {selected.profile.student_count} / {selected.profile.elderly_count}</dd>
                  <dt>房贷 / 房租</dt>
                  <dd>{selected.profile.has_housing_loan ? "有房贷" : "无"} / {selected.profile.has_housing_rent ? "有房租" : "无"}</dd>
                  <dt>独生子女</dt><dd>{selected.profile.is_only_child ? "是" : "否"}</dd>
                  <dt>继续教育</dt><dd>{selected.profile.education_level}</dd>
                  <dt>大病自付</dt><dd>{money(selected.profile.medical_self_paid)}</dd>
                  <dt>个人养老金</dt><dd>{money(selected.profile.pension_deposit)}</dd>
                </dl>
              ) : <p className="muted">未填写个人档案</p>}

              <h3>已申报扣除</h3>
              {selected.declarations.length ? (
                <div className="admin-chips">
                  {selected.declarations.map((item) => (
                    <span className="badge" key={item.item_code}>
                      {item.item_code} · {money(item.monthly_amount)} × {item.months} 月
                    </span>
                  ))}
                </div>
              ) : <p className="muted">无</p>}

              <h3>家庭联合优化</h3>
              {selected.household ? (
                <pre className="admin-json">{JSON.stringify(selected.household, null, 2)}</pre>
              ) : <p className="muted">无</p>}
            </div>

            <div>
              <h3>数据量</h3>
              <div className="admin-count-grid">
                {Object.entries(selected.counts).map(([key, value]) => (
                  <div key={key}><strong>{value}</strong><span>{key}</span></div>
                ))}
              </div>

              <h3>积分管理</h3>
              <div style={{ border: "1px solid hsl(var(--color-line))", borderRadius: 10, padding: 12, marginBottom: 14 }}>
                <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 6 }}>
                  <strong style={{ fontSize: 24 }}>{selected.points.balance}</strong>
                  <span className="muted">可用积分</span>
                </div>
                <p className="muted" style={{ margin: "0 0 10px", fontSize: 13 }}>
                  每日可手动领取 {selected.points.daily_grant} 积分，{selected.points.expire_days} 天过期；
                  {selected.points.daily_grant} 积分 ≈ ¥{selected.points.daily_value_cny.toFixed(2)} 模型成本。
                </p>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                  <input
                    type="number"
                    value={pointDelta}
                    onChange={(e) => setPointDelta(e.target.value)}
                    placeholder="+150 或 -50"
                    style={{ width: 130 }}
                  />
                  <input
                    value={pointReason}
                    onChange={(e) => setPointReason(e.target.value)}
                    placeholder="调整原因"
                    style={{ flex: 1, minWidth: 160 }}
                  />
                  <button className="btn" onClick={() => void adjustPoints()} disabled={pointBusy}>
                    {pointBusy ? "处理中…" : "调整积分"}
                  </button>
                </div>
                {pointError ? <div className="callout bad" style={{ margin: "6px 0" }}>{pointError}</div> : null}
                {pointNotice ? <div className="callout good" style={{ margin: "6px 0" }}>{pointNotice}</div> : null}
                {selected.points.transactions.length ? (
                  <ul className="admin-list">
                    {selected.points.transactions.slice(0, 6).map((tx) => (
                      <li key={tx.id}>
                        <strong style={{ color: tx.delta >= 0 ? "var(--good)" : "var(--bad)" }}>
                          {tx.delta > 0 ? "+" : ""}{tx.delta}
                        </strong>
                        <span>{tx.kind} · {tx.reason || "—"} · 余额 {tx.balance_after} · {fmt(tx.created_at)}</span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="muted">还没有积分流水</p>}
              </div>

              <h3>测算快照</h3>
              {selected.snapshots.length ? (
                <table className="tbl admin-small-table">
                  <thead><tr><th>期间</th><th>等级</th><th className="num">得分</th><th className="num">可退</th><th>时间</th></tr></thead>
                  <tbody>
                    {selected.snapshots.map((snap) => (
                      <tr key={snap.id}>
                        <td>{snap.period || "—"}</td>
                        <td>{snap.grade || "—"}</td>
                        <td className="num">{snap.final_score}</td>
                        <td className="num">{money(snap.refundable)}</td>
                        <td className="muted">{fmt(snap.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : <p className="muted">无</p>}

              <h3>问答会话</h3>
              {selected.qa_sessions.length ? (
                <ul className="admin-list">
                  {selected.qa_sessions.map((item) => (
                    <li key={item.id}>
                      <strong>{item.title}</strong>
                      <span>{item.messages} 条 · {fmt(item.updated_at)}</span>
                    </li>
                  ))}
                </ul>
              ) : <p className="muted">无</p>}

              <h3>最近审计</h3>
              {selected.audit_logs.length ? (
                <ul className="admin-list">
                  {selected.audit_logs.map((item, index) => (
                    <li key={`${item.created_at}-${index}`}>
                      <strong>{item.action}</strong>
                      <span>{item.detail || "—"} · {item.ip || "—"} · {fmt(item.created_at)}</span>
                    </li>
                  ))}
                </ul>
              ) : <p className="muted">无</p>}

              <h3>登录会话</h3>
              {selected.sessions.length ? (
                <ul className="admin-list">
                  {selected.sessions.map((item, index) => (
                    <li key={`${item.created_at}-${index}`}>
                      <strong>{item.revoked ? "已撤销" : "有效"}</strong>
                      <span>{fmt(item.created_at)} → {fmt(item.expires_at)}</span>
                    </li>
                  ))}
                </ul>
              ) : <p className="muted">无</p>}
            </div>
          </div>
        </section>
      ) : null}
      </>}
      </>}
    </main>
  );
}
