import { useEffect, useState } from "react";
import { errText, runFull } from "../api";
import type { FullResult, Profile } from "../types";
import { GradeRing, gradeBadgeClass } from "../components/GradeRing";
import { Metric, yuan } from "../components/Field";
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

export default function Dashboard({
  profile,
  onNavigate,
}: {
  profile: Profile;
  onNavigate: (p: "decision" | "credit" | "refund" | "qa") => void;
}) {
  const [data, setData] = useState<FullResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    runFull(profile)
      .then((d) => alive && setData(d))
      .catch((e) => alive && setError(errText(e)))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [profile]);

  const best = data?.decision.paths.find((p) => p.id === data.decision.recommended_path_id);
  const maxAbs = Math.max(...(data?.decision.paths.map((p) => Math.abs(p.net_cash)) ?? [1]), 1);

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
          <Stagger step={90} variant="fade-up" className="grid grid-3">
            <div className="card">
              <div className="card-title">
                当前信用等级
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
                    {data.credit.grade === "A" || data.credit.grade === "B" ? "可申请退税" : "不满足 A/B 门槛"}
                  </span>
                  <span className="muted">{data.credit.deduction_details.length} 项扣分</span>
                </div>
              </div>
            </div>

            <div className="card">
              <div className="card-title">
                留抵退税测算
                <small>{data.refund.eligible ? "资格通过" : "存在阻断"}</small>
              </div>
              <Metric
                label="可退税额"
                value={<AnimatedNumber value={data.refund.refundable_amount} format={yuan} />}
                sub={data.refund.industry_tier}
                tone={data.refund.eligible ? "good" : "bad"}
              />
              <div className="muted" style={{ marginTop: 10 }}>
                {data.refund.eligible ? "五项资格校验全部通过" : data.refund.blocked_reasons.join("；")}
              </div>
            </div>

            <div className="card">
              <div className="card-title">
                推荐路径
                <small>{best ? best.id : "无"}</small>
              </div>
              {best ? (
                <>
                  <Metric
                    label="净现金流"
                    value={<AnimatedNumber value={best.net_cash} format={yuan} />}
                    sub={`${best.name} · ${best.timeline_days} 天`}
                    tone={best.net_cash > 0 ? "good" : "bad"}
                  />
                  <div className="muted" style={{ marginTop: 10 }}>
                    投入 {yuan(best.cost)}，可退 {yuan(best.refund)}
                  </div>
                </>
              ) : (
                <div className="muted">当前无可行路径，需先处理阻断项。</div>
              )}
            </div>
          </Stagger>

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
            <button className="btn" onClick={() => onNavigate("decision")}>
              进入联合决策
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("credit")}>
              查看信用明细
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("refund")}>
              查看退税校验
            </button>
          </Reveal>
        </>
      ) : null}
    </>
  );
}
