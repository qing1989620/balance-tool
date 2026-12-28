import { useEffect, useState } from "react";
import { errText, runFull, api } from "../api";
import type { FullResult, ImpactResult, Profile } from "../types";
import { GradeRing, gradeBadgeClass } from "../components/GradeRing";
import { Metric, yuan, wan } from "../components/Field";
import { PathCard } from "../components/PathCard";
import {
  AnimatedNumber,
  Marquee,
  MorphText,
  Parallax,
  Reveal,
  SplitText,
  Stagger,
} from "../motion";

const TICKER = [
  "留抵退税以申请时的信用级别确定",
  "社保费自 2025-07-01 起纳入信用评价",
  "因留抵导致的零申报不影响评 A",
  "3 日内纠正可按 100% 修复扣分",
  "制造业等四行业可全额退还留抵",
  "新增留抵低于 50 万元不满足门槛",
];

type NavKey = "decision" | "credit" | "refund" | "qa" | "timeline" | "report";

export default function Dashboard({
  profile,
  onNavigate,
}: {
  profile: Profile;
  onNavigate: (p: NavKey) => void;
}) {
  const [data, setData] = useState<FullResult | null>(null);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    runFull(profile)
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(errText(e)))
      .finally(() => alive && setLoading(false));
    // 福利影响单独取：它比 full 慢一倍（每项扣分都要重算一次），不阻塞总览首屏
    api
      .impact(profile)
      .then((d) => alive && setImpact(d))
      .catch(() => alive && setImpact(null));
    return () => {
      alive = false;
    };
  }, [profile]);

  const best = data?.decision.paths.find((p) => p.id === data.decision.recommended_path_id);
  const maxAbs = Math.max(...(data?.decision.paths.map((p) => Math.abs(p.net_cash)) ?? [1]), 1);

  // 待办：全部由当前推演结果推导，不写死任何"示例待办"
  const todos: { title: string; due: string; note: string; level: "urgent" | "normal" }[] = [];
  if (data) {
    if (data.credit.deduction_details.length > 0) {
      todos.push({
        title: "纠正扣分项，争取按比例修复",
        due: "纠正后 3 日内提交效果最好",
        note: "规则：3 日内纠正按 100% 修复，30 日内 80%，超过 30 日 60%。实际以审核结果为准。",
        level: "urgent",
      });
    }
    if (!data.refund.eligible) {
      todos.push({
        title: "补齐留抵退税资格条件",
        due: "申请前完成",
        note: data.refund.blocked_reasons.join("；") || "存在未满足的资格条件。",
        level: "urgent",
      });
    } else {
      todos.push({
        title: "提交留抵退税申请",
        due: "资格有效期内",
        note: `按${data.refund.industry_tier}口径，预计可退 ${wan(data.refund.refundable_amount)}；以申请时信用级别为准。`,
        level: "normal",
      });
    }
    if (profile.social_insurance_arrears > 0) {
      todos.push({
        title: "清缴社保欠费",
        due: `欠缴 ${wan(profile.social_insurance_arrears)}`,
        note: "社保欠缴同时影响发票额度、留抵退税资格与银税互动贷款，是耦合最紧的一项。",
        level: "urgent",
      });
    }
  }

  const riskItems = impact?.items.filter((i) => i.refund_delta > 0) ?? [];
  const lossTotal = impact?.total_estimated_loss ?? 0;

  return (
    <>
      <Parallax range={26} className="page-glow">
        <div />
      </Parallax>

      <div className="page-head">
        <SplitText as="h1" text="决策总览" step={58} />
        <Reveal variant="blur" delay={180} as="p">
          输入同一套企业数据，系统先推演信用等级，再校验退税资格，最后对比三条决策路径的净现金流。
          所有数字来自确定性引擎，模型只负责
          <MorphText words={["解释", "编排", "复核"]} interval={2600} />
          。
        </Reveal>
      </div>

      <Reveal variant="fade" delay={260} className="ticker-wrap">
        <span className="ticker-label">政策速览</span>
        <Marquee items={TICKER} speed={34} />
      </Reveal>

      {error ? <div className="callout bad">接口未连通：{error}。请确认后端已在 8000 端口启动。</div> : null}

      {loading && !data ? (
        <div className="card">
          <span className="loading">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
            正在推演
          </span>
        </div>
      ) : null}

      {data ? (
        <>
          {/* 模块一：我的测算项目 */}
          <section className="work-section">
            <div className="work-section-head">
              <h2>我的测算项目</h2>
              <div className="work-section-actions">
                <button className="btn btn-ghost" onClick={() => onNavigate("report")}>
                  导出综合报告
                </button>
              </div>
            </div>

            <Stagger step={90} variant="fade-up" className="grid grid-3">
              <div className="card">
                <div className="card-title">
                  信用体检
                  <small>
                    起评分 {data.credit.start_score} · 扣 {data.credit.total_deduction} 分
                  </small>
                </div>
                <div className="grade-hero">
                  <GradeRing grade={data.credit.grade} score={data.credit.final_score} />
                  <div className="grade-meta">
                    <span className="score">
                      <AnimatedNumber value={data.credit.final_score} mode="spring" format={(n) => n.toFixed(1)} />
                      <small>分</small>
                    </span>
                    <span className={gradeBadgeClass(data.credit.grade)}>
                      {data.credit.grade === "A" || data.credit.grade === "B" ? "预计可申请退税" : "不满足 A/B 门槛"}
                    </span>
                    <span className="muted">{data.credit.deduction_details.length} 项扣分</span>
                  </div>
                </div>
                <button className="link-btn" onClick={() => onNavigate("credit")}>
                  查看扣分明细与福利影响 →
                </button>
              </div>

              <div className="card">
                <div className="card-title">
                  留抵退税测算
                  <small>按现行规则预计</small>
                </div>
                <Metric
                  label="预计可退税额"
                  value={<AnimatedNumber value={data.refund.refundable_amount} format={(n) => `${yuan(n)} 元`} />}
                  sub={
                    data.refund.eligible
                      ? data.refund.industry_tier
                      : `${data.refund.industry_tier} · 资格未通过，预计为 0`
                  }
                  tone={data.refund.eligible ? "good" : "bad"}
                />
                <div className="muted" style={{ marginTop: 10 }}>
                  {data.refund.eligible ? "五项资格校验全部通过" : data.refund.blocked_reasons.join("；")}
                </div>
                <button className="link-btn" onClick={() => onNavigate("refund")}>
                  查看五项校验与计算轨迹 →
                </button>
              </div>

              <div className="card">
                <div className="card-title">
                  联合决策
                  <small>{best ? `推荐：${best.name}` : "暂无可行路径"}</small>
                </div>
                {best ? (
                  <>
                    <Metric
                      label="预计净现金流"
                      value={<AnimatedNumber value={best.net_cash} format={yuan} />}
                      sub={`${best.name} · 约 ${best.timeline_days} 天`}
                      tone={best.net_cash > 0 ? "good" : "bad"}
                    />
                    <div className="muted" style={{ marginTop: 10 }}>
                      投入 {yuan(best.cost)}，可退 {yuan(best.refund)}
                    </div>
                  </>
                ) : (
                  <div className="muted">当前无可行路径，需先处理阻断项。</div>
                )}
                <button className="link-btn" onClick={() => onNavigate("decision")}>
                  进入三条路径对比 →
                </button>
              </div>
            </Stagger>
          </section>

          {/* 模块二 + 模块三 */}
          <div className="grid grid-2" style={{ alignItems: "start" }}>
            <section className="work-section">
              <div className="work-section-head">
                <h2>待办办理节点</h2>
                <span className="work-section-sub">按当前结果推导，非通用清单</span>
              </div>
              <div className="todo-list">
                {todos.length === 0 ? (
                  <div className="empty">当前没有需要立即办理的节点。</div>
                ) : (
                  todos.map((t) => (
                    <div className={`todo-row ${t.level}`} key={t.title}>
                      <div className="todo-mark" />
                      <div className="todo-body">
                        <div className="todo-title">{t.title}</div>
                        <div className="todo-due">{t.due}</div>
                        <div className="todo-note">{t.note}</div>
                      </div>
                    </div>
                  ))
                )}
                <button className="link-btn" onClick={() => onNavigate("timeline")}>
                  查看政策生效与截止时间线 →
                </button>
              </div>
            </section>

            <section className="work-section">
              <div className="work-section-head">
                <h2>风险漏享提醒</h2>
                <span className="work-section-sub">把扣分折算成预计少拿的钱</span>
              </div>
              <div className="card risk-card">
                {impact === null ? (
                  <div className="muted">正在估算…</div>
                ) : riskItems.length === 0 ? (
                  <div className="callout good">当前扣分没有跨过等级门槛，未发现由此产生的退税损失。</div>
                ) : (
                  <>
                    <div className="risk-total">
                      <span>预计少获得的留抵退税</span>
                      <strong>
                        <AnimatedNumber value={lossTotal} format={yuan} />
                        <em>元</em>
                      </strong>
                      <small>估算值，最终以主管税务机关核定为准</small>
                    </div>
                    <div className="risk-list">
                      {riskItems.map((i) => (
                        <div className="risk-row" key={i.item_id}>
                          <div className="risk-row-head">
                            <strong>{i.name}</strong>
                            <span className="risk-score">
                              扣 {i.points} 分 · {i.grade_without} → {i.grade_with} 级
                            </span>
                          </div>
                          <div className="risk-row-bar">
                            <span style={{ width: `${Math.min(100, (i.refund_delta / Math.max(lossTotal, 1)) * 100)}%` }} />
                          </div>
                          <div className="risk-row-foot">
                            <span className="muted">{i.clause}</span>
                            <span className="risk-amount">预计影响 {wan(i.refund_delta)}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </section>
          </div>

          {/* 模块四：路径与运行信息 */}
          <Reveal variant="clip" delay={120} className="card">
            <div className="card-title">
              三条路径对比
              <small>按净现金流排序</small>
            </div>
            <Stagger step={80} variant="fade-up" className="path-list">
              {data.decision.paths.map((p) => (
                <PathCard
                  key={p.id}
                  path={p}
                  recommended={p.id === data.decision.recommended_path_id}
                  maxAbsNet={maxAbs}
                />
              ))}
            </Stagger>
          </Reveal>

          <Reveal variant="fade-up" className="card">
            <div className="card-title">系统运行信息</div>
            <div className="grid grid-4">
              <Metric
                label="Trace ID"
                value={<span className="mono" style={{ fontSize: 14 }}>{data.trace.trace_id}</span>}
              />
              <Metric label="引擎调用" value={`${data.trace.spans.length} 次`} sub="credit → refund → decision" />
              <Metric label="规则库" value="v2026.11.1" sub="人工核验 2026-11-30" />
              <Metric label="模型参与" value="仅解释" sub="数值零参与" />
            </div>
          </Reveal>

          <Reveal variant="fade-up" className="toolbar" style={{ marginTop: 16 }}>
            <button className="btn" onClick={() => onNavigate("report")}>
              导出综合报告
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("decision")}>
              进入联合决策
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("qa")}>
              就这个结果提问
            </button>
          </Reveal>
        </>
      ) : null}
    </>
  );
}
