import { useEffect, useState } from "react";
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
    title: "先算信用，不算税",
    body: "按起评分与逐项扣分推演等级。社保欠缴按月扣 5 分，一步就能把 A 级压到 C 级。",
  },
  {
    title: "再看资格，不看金额",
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

  const run = async () => {
    if (!isProfileFilled(profile)) {
      setError("请至少填写行业、经营年限和新增留抵税额，空档案推演出来没有意义。");
      setData(null);
      return;
    }
    setLoading(true);
    setError("");
    try {
      setData(await runFull(profile));
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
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
          这个页面回答的不是“我能退多少”，而是“先做哪一步最划算”。
          把补缴成本、信用修复、退税资格、申请时点放在同一条时间线上比较。
        </Reveal>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">企业数据</div>
          <ProfileForm profile={profile} onChange={onChange} />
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
            <div className="card">
              <div className="empty">填写左侧数据后点击“生成决策路径”</div>
            </div>
          )}
        </div>
      </div>

      <Reveal variant="fade" className="story-intro">
        <div className="story-kicker">推演逻辑</div>
        <div className="story-heading">为什么不是先算退税额</div>
      </Reveal>
      <StickyStory steps={STEPS} />
    </>
  );
}
