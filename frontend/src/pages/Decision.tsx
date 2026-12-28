import { CaseSummary } from "../components/CaseSummary";
import { useEffect, useRef, useState } from "react";
import { isProfileFilled } from "../types";
import { errText, runFull } from "../api";
import type { FullResult, Profile } from "../types";
import { ProfileForm } from "../components/ProfileForm";
import { GradeRing, gradeBadgeClass } from "../components/GradeRing";
import { Metric, yuan } from "../components/Field";
import { PathCard } from "../components/PathCard";
import { AnimatedNumber, Reveal, SplitText, Stagger, StickyStory, type StoryStep } from "../motion";

const STEPS: StoryStep[] = [
  {
    title: "核对信用记录",
    body: "按起评分与逐项扣分推演等级。逐项查看扣分记录对应的依据。",
  },
  {
    title: "检查申请条件",
    body: "留抵退税的第一道闸门是 A/B 级。等级不够，退税额算得再准也是零。",
  },
  {
    title: "最后比净现金流",
    body: "补缴成本、可退税额、审核周期放在同一条时间线上比较，得出先做哪一步。",
  },
];

export default function Decision({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (p: Profile) => void;
}) {
  const [data, setData] = useState<FullResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const revision = useRef(0);
  const update = (next: Profile) => {
    revision.current++;
    setData(null);
    setLoading(false);

    setError("");
    onChange(next);
  };
  const run = async () => {
    const id = ++revision.current;
    setData(null);
    if (!isProfileFilled(profile)) {
      setError("请先填写经营年限、留抵税额或信用记录等业务信息。");
      setData(null);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const full = await runFull(profile);
      if (id === revision.current) setData(full);
    } catch (e) {
      if (id === revision.current) setError(errText(e));
    } finally {
      if (id === revision.current) setLoading(false);
    }
  };

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("demo") === "1") {
      void run();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const maxAbs = Math.max(...(data?.decision.paths.map((p) => Math.abs(p.net_cash)) ?? [1]), 1);
  const best = data?.decision.paths.find((p) => p.id === data.decision.recommended_path_id);

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="联合决策" step={62} />
        <Reveal variant="blur" delay={200} as="p">
          比较不同申请时点的补缴成本、预计退税额和净现金流。
        </Reveal>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">企业数据</div>
          <ProfileForm profile={profile} onChange={update} />
          <div className="btn-row">
            <button className="btn" onClick={run} disabled={loading}>
              {loading ? "推演中…" : "生成决策路径"}
            </button>
          </div>
          {error ? <div className="callout bad" style={{ marginTop: 12 }}>{error}</div> : null}
        </div>

        <div>
          {data ? (
            <>
              <div className="card">
                <div className="card-title">
                  推演起点
                  <small>不修复时的状态</small>
                </div>
                <div className="grade-hero">
                  <GradeRing grade={data.credit.grade} score={data.credit.final_score} />
                  <div className="grade-meta">
                    <span className="score">
                      <AnimatedNumber value={data.credit.final_score} mode="spring" format={(n) => n.toFixed(1)} />
                      <small>分</small>
                    </span>
                    <span className={gradeBadgeClass(data.credit.grade)}>信用 {data.credit.grade}</span>
                    <span className="muted">
                      退税资格：{data.refund.eligible ? "通过" : "不通过"}
                    </span>
                  </div>
                </div>
                {!data.refund.eligible ? (
                  <div className="callout bad" style={{ marginTop: 14 }}>
                    {data.refund.blocked_reasons.join("；")}
                  </div>
                ) : null}
              </div>

              <div className="card">
                <div className="card-title">
                  三条路径
                  <small>净现金流从高到低</small>
                </div>
                <Stagger step={80} variant="scale" className="path-list">
                  {[...data.decision.paths]
                    .sort((a, b) => b.net_cash - a.net_cash)
                    .map((p) => (
                      <PathCard
                        key={p.id}
                        path={p}
                        recommended={p.id === data.decision.recommended_path_id}
                        maxAbsNet={maxAbs}
                      />
                    ))}
                </Stagger>
              </div>

              <div className="card">
                <div className="card-title">结论</div>
                <div className="callout good">{data.decision.summary}</div>
                {best ? (
                  <div className="grid grid-3" style={{ marginTop: 16 }}>
                    <Metric label="推荐路径" value={best.id} sub={best.name} />
                    <Metric
                      label="净现金流"
                      value={<AnimatedNumber value={best.net_cash} format={yuan} />}
                      tone="good"
                    />
                    <Metric label="信用变化" value={`${data.credit.grade} → ${best.final_grade}`} sub="补缴后" />
                  </div>
                ) : null}
              </div>

              <div className="card">
                <div className="card-title">
                  计算链路
                  <small>Trace 可回放</small>
                </div>
                <div className="trace">
                  {data.trace.spans.map((s, i) => (
                    <div className="trace-row" key={i}>
                      <span>
                        {s.kind} / {s.name}
                      </span>
                      <span>
                        {s.duration_ms} ms · {s.status}
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="card-title">假设与依据</div>
                <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-2)", fontSize: 12.5 }}>
                  {data.decision.assumptions.map((a, i) => (
                    <li key={i}>{a}</li>
                  ))}
                </ul>
                <div className="divider" />
                <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-2)", fontSize: 12.5 }}>
                  {data.decision.policy_citations.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            </>
          ) : (
            <CaseSummary profile={profile} action="生成决策路径" loading={loading} />
          )}
        </div>
      </div>

      <Reveal variant="fade" className="story-intro">
        <div className="story-kicker">推演逻辑</div>
        <div className="story-heading">信用与退税如何影响现金流</div>
      </Reveal>
      <StickyStory steps={STEPS} />
    </>
  );
}
