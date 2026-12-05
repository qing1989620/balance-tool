import { useEffect, useState } from "react";
import { errText, runFull } from "../api";
import type { CreditResult, Profile } from "../types";
import { ProfileForm } from "../components/ProfileForm";
import { GradeRing, gradeBadgeClass } from "../components/GradeRing";
import { Metric, yuan } from "../components/Field";
import { AnimatedNumber, Reveal, ScrollZoom, SplitText } from "../motion";

export default function CreditCheck({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (p: Profile) => void;
}) {
  const [result, setResult] = useState<CreditResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const run = async () => {
    setLoading(true);
    setError("");
    try {
      const full = await runFull(profile);
      setResult(full.credit);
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

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="信用体检" step={62} />
        <Reveal variant="blur" delay={200} as="p">
          按《纳税缴费信用管理办法》的起评分与扣分指标逐项推演，只回答“按规则会扣几分”，
          不预测企业实际经营行为。
        </Reveal>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">企业数据</div>
          <ProfileForm profile={profile} onChange={onChange} />
          <div className="btn-row">
            <button className="btn" onClick={run} disabled={loading}>
              {loading ? "推演中…" : "开始推演"}
            </button>
          </div>
          {error ? <div className="callout bad" style={{ marginTop: 12 }}>{error}</div> : null}
        </div>

        <div>
          {result ? (
            <>
              <div className="card">
                <div className="card-title">
                  推演结果
                  <small>规则库 v2026.11.1</small>
                </div>
                <div className="grade-hero">
                  <GradeRing grade={result.grade} score={result.final_score} />
                  <div className="grade-meta">
                    <span className="score">
                      <AnimatedNumber value={result.final_score} mode="spring" format={(n) => n.toFixed(1)} />
                      <small>分</small>
                    </span>
                    <span className={gradeBadgeClass(result.grade)}>信用等级 {result.grade}</span>
                    <span className="muted">
                      起评 {result.start_score} − 扣分 {result.total_deduction}
                    </span>
                  </div>
                </div>
                {result.blocks_a.length > 0 ? (
                  <div className="callout warn" style={{ marginTop: 16 }}>
                    <strong>不能评为 A 级：</strong>
                    {result.blocks_a.join("；")}
                  </div>
                ) : result.final_score >= 90 ? (
                  <div className="callout good" style={{ marginTop: 16 }}>
                    得分已达 90 分且未发现阻断情形，可评为 A 级。
                  </div>
                ) : (
                  <div className="callout" style={{ marginTop: 16 }}>
                    当前得分 {result.final_score} 分，未达 90 分门槛；即使提升至 90 分以上，仍需核查是否存在阻断评 A 的情形。
                  </div>
                )}
              </div>

              <Reveal variant="fade-up" delay={60} className="card">
                <div className="card-title">扣分明细</div>
                {result.deduction_details.length === 0 ? (
                  <div className="empty">无扣分项</div>
                ) : (
                  <table className="tbl">
                    <thead>
                      <tr>
                        <th>指标</th>
                        <th>规则</th>
                        <th className="num">扣分</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.deduction_details.map((d) => (
                        <tr key={d.item_id}>
                          <td>
                            {d.name}
                            <div className="muted mono">{d.item_id}</div>
                          </td>
                          <td className="muted">
                            每{d.months > 0 ? "月" : "次"}扣 {d.deduct} 分 · {d.months > 0 ? `${d.months} 个月` : `${d.times} 次`}
                          </td>
                          <td className="num">−{d.points}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </Reveal>

              <Reveal variant="fade-up" delay={80} className="card">
                <div className="card-title">政策依据</div>
                <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-2)", fontSize: 13 }}>
                  {result.policy_citations.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
                {result.notes.length > 0 ? (
                  <div className="callout" style={{ marginTop: 14 }}>
                    {result.notes.join(" ")}
                  </div>
                ) : null}
              </Reveal>

              <ScrollZoom min={0.96}>
                <div className="card">
                  <div className="card-title">
                    修复空间参考
                    <small>3 日内纠正按 100% 修复</small>
                  </div>
                  <div className="grid grid-3">
                    <Metric label="社保欠缴" value={yuan(profile.social_insurance_arrears)} sub="补缴后移除 D03" />
                    <Metric
                      label="可恢复分值"
                      value={`+${result.deduction_details.filter((d) => d.item_id === "D03").reduce((s, d) => s + d.points, 0)}`}
                      sub="按 100% 修复估算"
                    />
                    <Metric
                      label="修复后得分"
                      value={
                        <AnimatedNumber
                          mode="spring"
                          value={Math.min(
                            100,
                            result.final_score +
                              result.deduction_details.filter((d) => d.item_id === "D03").reduce((s, d) => s + d.points, 0)
                          )}
                          format={(n) => n.toFixed(1)}
                        />
                      }
                      sub="未含整体守信加分"
                    />
                  </div>
                </div>
              </ScrollZoom>
            </>
          ) : (
            <div className="card">
              <div className="empty">填写左侧数据后点击“开始推演”</div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
