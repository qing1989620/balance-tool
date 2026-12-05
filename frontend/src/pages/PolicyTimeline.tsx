/**
 * 政策时间线。
 *
 * 解决的问题：政策信息散落在各处——生效日在一条、截止日在另一条、
 * "还剩几天"要靠自己算。这一页把发布/生效、截止/失效集中到一条轴上，
 * 并把"快到期"单独拎出来提醒。
 *
 * 数据全部来自 data/policies.ts，不新增任何一条政策；
 * 解析不出标准日期的（如"每年 12 月"）如实标为常规窗口，不硬凑成一个日期。
 */
import { useEffect, useMemo, useState } from "react";
import { api, errText } from "../api";
import type { PolicyChanges } from "../types";
import { POLICIES, type PolicyPoster } from "../data/policies";
import { REGIONS, localCount, matchesRegion, regionOf } from "../data/regions";
import { Reveal, SplitText } from "../motion";

/** 从"2025-09-01""2024-12-15 全国推开"这类文本里取出日期；取不到返回 null。 */
function toDate(text?: string): Date | null {
  if (!text) return null;
  const m = text.match(/(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return null;
  const d = new Date(`${m[1]}-${m[2]}-${m[3]}T00:00:00`);
  return Number.isNaN(d.getTime()) ? null : d;
}

const DAY = 86_400_000;

function daysBetween(from: Date, to: Date): number {
  return Math.round((to.getTime() - from.getTime()) / DAY);
}

function fmt(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

interface Row {
  policy: PolicyPoster;
  start: Date | null;
  end: Date | null;
  daysLeft: number | null;
  state: "expired" | "urgent" | "watch" | "active" | "regular";
}

function buildRows(list: PolicyPoster[]): Row[] {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  return list.map((policy) => {
    const start = toDate(policy.effective);
    const end = toDate(policy.deadline);
    const daysLeft = end ? daysBetween(today, end) : null;

    let state: Row["state"] = "regular";
    if (end && daysLeft !== null) {
      if (daysLeft < 0) state = "expired";
      else if (daysLeft <= 90) state = "urgent";
      else if (daysLeft <= 365) state = "watch";
      else state = "active";
    } else if (start && start <= today) {
      state = "active";
    }
    return { policy, start, end, daysLeft, state };
  });
}

const STATE_LABEL: Record<Row["state"], string> = {
  expired: "已过截止",
  urgent: "即将截止",
  watch: "年内截止",
  active: "生效中",
  regular: "常规窗口",
};

export default function PolicyTimeline() {
  const [audience, setAudience] = useState<"all" | "c" | "b">("all");
  const [changes, setChanges] = useState<PolicyChanges | null>(null);
  const [changesError, setChangesError] = useState("");

  useEffect(() => {
    api
      .policyChanges()
      .then(setChanges)
      .catch((e) => setChangesError(errText(e)));
  }, []);
  // 存 label 而不是 scope：多个省市都回落到「全国」口径，按 scope 存会在选择器里出现重复值
  const [regionLabel, setRegionLabel] = useState(REGIONS[0].label);
  const regionOpt = REGIONS.find((r) => r.label === regionLabel) ?? REGIONS[0];
  const region = regionOpt.scope;

  const rows = useMemo(() => {
    const filtered = POLICIES.filter(
      (p) => (audience === "all" || p.audience === audience) && matchesRegion(p.id, region)
    );
    return buildRows(filtered);
  }, [audience, region]);

  const byDate = useMemo(
    () => [...rows].sort((a, b) => (a.start?.getTime() ?? 0) - (b.start?.getTime() ?? 0)),
    [rows]
  );

  const expiring = useMemo(
    () =>
      rows
        .filter((r) => r.state === "urgent" || r.state === "watch" || r.state === "expired")
        .sort((a, b) => (a.daysLeft ?? 0) - (b.daysLeft ?? 0)),
    [rows]
  );

  const local = localCount(region);

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策时间线" step={54} />
        <Reveal variant="blur" delay={150} as="p">
          把「什么时候生效、什么时候截止、还剩几天」放在一条轴上。
          截止日前的提醒都按现行文件计算，具体以主管部门最新公告为准。
        </Reveal>
      </div>

      <div className="tl-toolbar">
        <div className="tl-seg">
          {(["all", "b", "c"] as const).map((k) => (
            <button
              key={k}
              className={`tl-seg-btn${audience === k ? " on" : ""}`}
              onClick={() => setAudience(k)}
            >
              {k === "all" ? "全部" : k === "b" ? "企业" : "个人"}
            </button>
          ))}
        </div>

        <label className="tl-region">
          <span>适用地区</span>
          <select value={regionLabel} onChange={(e) => setRegionLabel(e.target.value)}>
            {REGIONS.map((r) => (
              <option key={r.label} value={r.label}>
                {r.label}
                {r.hasLocal && r.scope !== "全国" ? " · 有地方专项" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* 选"全国"时不提示缺地方数据——那是设计如此，不是缺口 */}
      {region !== "全国" && local === 0 ? (
        <div className="callout warn">
          {regionLabel}目前没有地方专项政策入库，以下仅展示全国通用政策。
          地方口径（如房租扣除标准、留抵退税地方配套）尚未采集，不做推测。
        </div>
      ) : null}

      <div className="tl-layout">
        <Reveal variant="fade-up" className="card">
          <div className="card-title">
            发布与生效
            <small>
              按生效日排序 · 共 {byDate.length} 条
              {POLICIES.length > rows.length
                ? `（另有 ${POLICIES.length - rows.length} 条地方专项，切换地区可见）`
                : ""}
            </small>
          </div>
          <div className="tl-axis">
            {byDate.map((row) => (
              <div className={`tl-node ${row.state}`} key={row.policy.id}>
                <div className="tl-date">
                  {row.start ? fmt(row.start) : row.policy.effective}
                  {row.policy.effective.includes("每年") ? <em>（年度）</em> : null}
                </div>
                <div className="tl-dot" />
                <div className="tl-body">
                  <div className="tl-title">
                    {row.policy.title}
                    <span className={`tl-badge ${row.state}`}>{STATE_LABEL[row.state]}</span>
                    {regionOf(row.policy.id) !== "全国" ? (
                      <span className="tl-badge local">{regionOf(row.policy.id)}</span>
                    ) : null}
                  </div>
                  <div className="tl-docno">{row.policy.docNo}</div>
                  <div className="tl-meta">
                    {row.end ? `截止 ${fmt(row.end)}` : row.policy.deadline ?? "长期有效，无固定截止日"}
                    {row.daysLeft !== null ? (
                      <span className={row.daysLeft < 0 ? "is-past" : row.daysLeft <= 90 ? "is-urgent" : ""}>
                        {row.daysLeft < 0 ? `已过 ${-row.daysLeft} 天` : `还剩约 ${row.daysLeft} 天`}
                      </span>
                    ) : null}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </Reveal>

        <div className="tl-side">
          <Reveal variant="fade-up" className="card">
            <div className="card-title">
              到期提醒
              <small>90 天内为紧急，一年内为关注</small>
            </div>
            {expiring.length === 0 ? (
              <div className="empty">当前没有临近截止的政策。</div>
            ) : (
              <div className="expire-list">
                {expiring.map((row) => (
                  <div className={`expire-row ${row.state}`} key={row.policy.id}>
                    <div className="expire-days">
                      {row.daysLeft !== null && row.daysLeft >= 0 ? row.daysLeft : "—"}
                      <span>天</span>
                    </div>
                    <div className="expire-body">
                      <strong>{row.policy.title}</strong>
                      <span className="muted">
                        {row.end ? `截止 ${fmt(row.end)}` : row.policy.deadline}
                      </span>
                      <span className="expire-action">{row.policy.actions[0]}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Reveal>

          <Reveal variant="fade-up" className="card">
            <div className="card-title">
              原文变更检测
              <small>比对采集哈希与人工核验基线</small>
            </div>
            {changesError ? (
              <div className="muted">变更检测不可用：{changesError}</div>
            ) : !changes ? (
              <div className="muted">正在核对…</div>
            ) : changes.total_changes === 0 ? (
              <div className="callout good">
                {changes.documents} 份原文与基线一致（基线建立于
                {changes.baseline_created_at?.slice(0, 10) ?? "—"}），可继续沿用当前规则库。
              </div>
            ) : (
              <>
                <div className="callout warn">
                  检测到 <strong>{changes.total_changes}</strong> 处原文变化：
                  变更 {changes.changed.length}、新增 {changes.added.length}、移除 {changes.removed.length}。
                  需人工重新核验后再更新规则库。
                </div>
                <ul className="chg-list">
                  {changes.changed.map((c) => (
                    <li key={c.id}>
                      <span className="mono">{c.id}</span>
                      {c.title}
                      <em>字符 {c.char_delta > 0 ? `+${c.char_delta}` : c.char_delta}</em>
                    </li>
                  ))}
                  {changes.added.map((c) => (
                    <li key={c.id}>
                      <span className="mono">{c.id}</span>
                      {c.title}
                      <em>新增</em>
                    </li>
                  ))}
                </ul>
              </>
            )}
            <p className="muted" style={{ fontSize: 11, lineHeight: 1.7, marginTop: 8 }}>
              {changes?.note ?? "只报警、不改规则库。"}
            </p>

            {changes?.auto ? (
              <div className="auto-check">
                <div className="auto-check-head">
                  每日自动检测
                  <small>定时抓原文算指纹，与上次比对</small>
                </div>
                {!changes.auto.last_run_at ? (
                  <div className="muted" style={{ fontSize: 12 }}>
                    尚未运行。服务器定时任务会在每天 07:30 抓一次原文；也可手动执行
                    <code>scripts/policy_watch_cron.py</code>。
                  </div>
                ) : (
                  <>
                    <div className={`auto-check-line${changes.auto.has_alert ? " alert" : ""}`}>
                      最近一次 <strong>{changes.auto.last_run_at.slice(0, 16).replace("T", " ")}</strong>
                      ，抓取 {changes.auto.last_summary?.documents ?? changes.auto.documents} 份
                      {changes.auto.last_summary?.errors
                        ? `，${changes.auto.last_summary.errors} 份抓取失败`
                        : ""}
                      。{changes.auto.has_alert
                        ? `发现变更 ${changes.auto.last_summary?.changed ?? 0}、新增 ${changes.auto.last_summary?.added ?? 0}、移除 ${changes.auto.last_summary?.removed ?? 0}，需人工核验。`
                        : "自上次检测以来原文无变化。"}
                    </div>
                    {changes.auto.history.length > 1 ? (
                      <div className="auto-check-hist">
                        {changes.auto.history.slice(1, 6).map((h) => (
                          <span key={h.at} className={h.changed + h.added + h.removed > 0 ? "on" : ""}>
                            {h.at.slice(5, 10)}
                            {h.changed + h.added + h.removed > 0 ? ` · ${h.changed + h.added + h.removed} 处` : " · 无变化"}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </>
                )}
              </div>
            ) : null}
          </Reveal>

          <Reveal variant="fade-up" className="card">
            <div className="card-title">为什么不自动推送通知</div>
            <p className="muted" style={{ lineHeight: 1.8, fontSize: 12.5 }}>
              本平台目前按规则库版本（每条政策带文号与核验日期）展示口径。
              政策原文修订后，需要重新核验并升版本号才会更新——
              所以这里的做法是"检测到就报警 + 等人核验"，而不是直接把变化推给你当结论。
              需要确认某条政策是否已修订时，请以文号检索原文。
            </p>
          </Reveal>
        </div>
      </div>
    </>
  );
}
