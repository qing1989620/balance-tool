import { CaseSummary } from "../components/CaseSummary";
import { useEffect, useRef, useState } from "react";
import { api, errText, runFull } from "../api";
import type { CreditIndicators, CreditResult, ImpactResult, Profile, RepairTier } from "../types";
import { ProfileForm } from "../components/ProfileForm";
import { GradeRing, gradeBadgeClass } from "../components/GradeRing";
import { Metric, wan, yuan } from "../components/Field";
import { AnimatedNumber, Reveal, ScrollZoom, SplitText } from "../motion";

interface RepairInfo {
  before_score: number;
  before_grade: string;
  after_score: number;
  restored_points: number;
  rule: string;
  ratio: number;
  affected_points?: number;
  tiers?: RepairTier[];
  note: string;
}

const DAY_OPTIONS = [
  { value: 3, label: "3 日内纠正（按 100% 修复）" },
  { value: 15, label: "30 日内纠正（按 80% 修复）" },
  { value: 45, label: "超过 30 日纠正（按 60% 修复）" },
];

/** 扣分指标 → 可能受影响的政策资格。只写定性联动，不编造金额。 */
const AFFECTED_RIGHTS = [
  "信用等级（决定能否评 A/B 级）",
  "增值税留抵退税资格（要求 A/B 级）",
  "发票领用额度与最高开票限额",
  "银税互动信用贷款准入",
];

export default function CreditCheck({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (p: Profile) => void;
}) {
  const [result, setResult] = useState<CreditResult | null>(null);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [indicators, setIndicators] = useState<CreditIndicators | null>(null);
  const [repair, setRepair] = useState<RepairInfo | null>(null);
  const [repairDays, setRepairDays] = useState(3);
  const [picked, setPicked] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [repairing, setRepairing] = useState(false);
  const [error, setError] = useState("");

  const revision = useRef(0);
  const update = (next: Profile) => {
    revision.current++;
    setResult(null); setImpact(null); setRepair(null);
    setLoading(false);
    setRepairing(false);
    setError("");
    onChange(next);
  };
  const run = async () => {
    const id = ++revision.current;
    setResult(null); setImpact(null); setRepair(null);
    setLoading(true);
    setError("");
    try {
      const full = await runFull(profile);
      if (id !== revision.current) return;
      setResult(full.credit);
      setPicked(full.credit.deduction_details.map((d) => d.item_id));
      api.impact(profile).then(value => { if (id === revision.current) setImpact(value); }).catch(() => {});
    } catch (e) {
      if (id === revision.current) setError(errText(e));
    } finally {
      if (id === revision.current) setLoading(false);
    }
  };

  useEffect(() => {
    api.indicators().then(setIndicators).catch(() => setIndicators(null));
    if (new URLSearchParams(window.location.search).get("demo") === "1") {
      void run();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const simulateRepair = async () => {
    if (picked.length === 0) {
      setError("先勾选至少一项要修复的扣分项");
      return;
    }
    const version = revision.current;
    setRepairing(true);
    setError("");
    try {
      const r = await api.repairPreview(profile, picked, repairDays);
      if (version === revision.current) setRepair(r);
    } catch (e) {
      if (version === revision.current) setError(errText(e));
    } finally {
      if (version === revision.current) setRepairing(false);
    }
  };

  const presentIds = new Set(result?.deduction_details.map((d) => d.item_id) ?? []);

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="信用体检" step={62} />
        <Reveal variant="blur" delay={200} as="p">
          按《纳税缴费信用管理办法》的起评分与扣分指标逐项推演，只回答「按规则会扣几分」，
          不预测企业实际经营行为。等级与金额均为<strong>预计</strong>结果，以主管税务机关认定为准。
        </Reveal>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">企业数据</div>
          <ProfileForm profile={profile} onChange={update} />
          <div className="btn-row">
            <button className="btn" onClick={run} disabled={loading || repairing}>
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
                  <small>规则库 v{indicators?.meta.version ?? "2026.11.1"}</small>
                </div>
                <div className="grade-hero">
                  <GradeRing grade={result.grade} score={result.final_score} />
                  <div className="grade-meta">
                    <span className="score">
                      <AnimatedNumber value={result.final_score} mode="spring" format={(n) => n.toFixed(1)} />
                      <small>分</small>
                    </span>
                    <span className={gradeBadgeClass(result.grade)}>预计等级 {result.grade}</span>
                    <span className="muted">
                      起评 {result.start_score} − 扣分 {result.total_deduction}
                    </span>
                  </div>
                </div>

                {/* 分值旁直接给出预估福利差额：分数不是目的，资格才是 */}
                {impact && impact.total_estimated_loss > 0 ? (
                  <div className="grade-impact">
                    <span className="grade-impact-label">这一等级对应的预计福利差额</span>
                    <span className="grade-impact-value">−{wan(impact.total_estimated_loss)}</span>
                    <span className="grade-impact-sub">
                      按留抵退税口径估算；当前预计可退 {wan(impact.current_refund)}
                    </span>
                  </div>
                ) : null}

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
                <div className="card-title">
                  扣分明细
                  <small>右侧为该项的预计福利影响</small>
                </div>
                {result.deduction_details.length === 0 ? (
                  <div className="empty">无扣分项</div>
                ) : (
                  <table className="tbl">
                    <thead>
                      <tr>
                        <th>指标</th>
                        <th>规则</th>
                        <th className="num">扣分</th>
                        <th className="num">预计影响退税额</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.deduction_details.map((d) => {
                        const hit = impact?.items.find((i) => i.item_id === d.item_id);
                        return (
                          <tr key={d.item_id}>
                            <td>
                              {d.name}
                              <div className="muted mono">{d.item_id}</div>
                            </td>
                            <td className="muted">
                              每{d.months > 0 ? "月" : "次"}扣 {d.deduct} 分 ·{" "}
                              {d.months > 0 ? `${d.months} 个月` : `${d.times} 次`}
                            </td>
                            <td className="num">−{d.points}</td>
                            <td className="num">
                              {hit && hit.refund_delta > 0 ? (
                                <span className="risk-amount">{wan(hit.refund_delta)}</span>
                              ) : (
                                <span className="muted">未跨档</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
                {impact && impact.items.some((i) => i.grade_dropped) ? (
                  <div className="callout warn" style={{ marginTop: 12 }}>
                    其中 {impact.items.filter((i) => i.grade_dropped).length} 项让等级跨过了门槛，
                    直接影响留抵退税资格——分数下降不是重点，丢资格才是。
                  </div>
                ) : null}
              </Reveal>

              {/* 信用修复路径模拟器 */}
              <Reveal variant="fade-up" delay={80} className="card">
                <div className="card-title">
                  信用修复路径模拟
                  <small>选择要补救的项目与纠正时点</small>
                </div>

                {result.deduction_details.length === 0 ? (
                  <div className="empty">当前没有扣分项，无需修复。</div>
                ) : (
                  <>
                    <div className="repair-picks">
                      {result.deduction_details.map((d) => (
                        <label key={d.item_id} className={`repair-chip${picked.includes(d.item_id) ? " on" : ""}`}>
                          <input
                            type="checkbox"
                            checked={picked.includes(d.item_id)}
                            disabled={repairing}
                            onChange={() => {
                              setRepair(null);
                              setPicked((prev) =>
                                prev.includes(d.item_id)
                                  ? prev.filter((x) => x !== d.item_id)
                                  : [...prev, d.item_id]
                              );
                            }}
                          />
                          {d.name}
                          <em>−{d.points} 分</em>
                        </label>
                      ))}
                    </div>

                    <div className="repair-bar">
                      <select disabled={repairing} value={repairDays} onChange={(e) => { setRepair(null); setRepairDays(Number(e.target.value)); }}>
                        {DAY_OPTIONS.map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                      </select>
                      <button className="btn" onClick={simulateRepair} disabled={repairing}>
                        {repairing ? "模拟中…" : "模拟恢复结果"}
                      </button>
                    </div>

                    {repair ? (
                      <div className="repair-result">
                        <div className="grid grid-3">
                          <Metric
                            label="预计恢复分值"
                            value={`+${repair.restored_points}`}
                            sub={repair.rule}
                            tone="good"
                          />
                          <Metric
                            label="修复后得分（预计）"
                            value={
                              <AnimatedNumber mode="spring" value={repair.after_score} format={(n) => n.toFixed(1)} />
                            }
                            sub={`修复前 ${repair.before_score} 分`}
                          />
                          <Metric
                            label="修复比例"
                            value={`${Math.round(repair.ratio * 100)}%`}
                            sub="以纠正时间认定为准"
                          />
                        </div>

                        {repair.tiers?.length ? (
                          <div className="repair-tiers">
                            <div className="repair-tiers-head">
                              不同纠正时点的修复结果
                              <small>比例与条件来自规则库，不是页面写死的</small>
                            </div>
                            <table>
                              <thead>
                                <tr>
                                  <th>档位</th>
                                  <th>条件</th>
                                  <th>比例</th>
                                  <th>恢复分值</th>
                                  <th>修复后得分</th>
                                </tr>
                              </thead>
                              <tbody>
                                {repair.tiers.map((t) => (
                                  <tr key={t.id} className={t.applicable ? "on" : ""}>
                                    <td>
                                      {t.name}
                                      {t.auto_apply ? null : <em className="tier-flag">需认定</em>}
                                      {t.applicable ? <em className="tier-now">当前</em> : null}
                                    </td>
                                    <td>{t.condition}</td>
                                    <td>{Math.round(t.ratio * 100)}%</td>
                                    <td>+{t.restored_points}</td>
                                    <td>{t.after_score}</td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                            <div className="muted repair-tier-note">
                              标「需认定」的一档与前一档的条件表述相同，具体适用哪一档以主管税务机关认定为准，
                              引擎不自动套用；表中数值均为<strong>预计</strong>。
                            </div>
                          </div>
                        ) : null}

                        <ol className="repair-steps">
                          <li>
                            <strong>先做能 100% 修复的</strong>
                            <span>失信行为发生后 3 日内纠正，按 100% 修复原扣分分值。</span>
                          </li>
                          <li>
                            <strong>再处理欠缴类</strong>
                            <span>欠缴税费按补缴比例与及时性综合计算，凭证要留全。</span>
                          </li>
                          <li>
                            <strong>审核周期预留 15 个工作日</strong>
                            <span>
                              受理修复申请后一般 15 个工作日内完成审核；跨档前不要把申请退税排在修复完成前。
                            </span>
                          </li>
                        </ol>

                        <div className="callout" style={{ marginTop: 10 }}>
                          {repair.note} 实际恢复情况可能受审核结果、纠正时间认定等因素影响，此处为
                          <strong>预计</strong>值。
                        </div>
                      </div>
                    ) : null}
                  </>
                )}
              </Reveal>

              {/* 行为预警 */}
              <Reveal variant="fade-up" delay={100} className="card">
                <div className="card-title">
                  行为预警
                  <small>可能导致信誉分下降的行为 · 来自规则库</small>
                </div>
                {indicators ? (
                  <>
                    <div className="warn-grid">
                      {indicators.items.map((item) => {
                        const active = presentIds.has(item.id);
                        return (
                          <div className={`warn-item${active ? " active" : ""}`} key={item.id}>
                            <div className="warn-item-head">
                              <strong>{item.name}</strong>
                              <span className="warn-deduct">
                                每{item.unit}扣 {item.deduct} 分
                              </span>
                            </div>
                            <div className="warn-item-note">{item.note || item.clause}</div>
                            <span className={`warn-state${active ? " on" : ""}`}>
                              {active ? "你的档案中已勾选" : "未勾选"}
                            </span>
                          </div>
                        );
                      })}
                    </div>

                    <div className="warn-rights">
                      <div className="warn-rights-title">信誉分下降后可能受影响的资格</div>
                      <ul>
                        {AFFECTED_RIGHTS.map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>
                      <p className="muted">
                        具体联动关系以各地征管口径为准，此处只列规则明确提及的四类；
                        金额影响见上方「预计影响退税额」。
                      </p>
                    </div>

                    {indicators.no_a_conditions.length > 0 ? (
                      <div className="warn-na">
                        <div className="warn-rights-title">不得评为 A 级的情形</div>
                        <ul>
                          {indicators.no_a_conditions.map((c) => (
                            <li key={c.id}>
                              {c.name}
                              <span className="muted">（{c.clause}）</span>
                              {c.exception ? <div className="warn-exception">例外：{c.exception}</div> : null}
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </>
                ) : (
                  <div className="muted">规则库指标加载中…</div>
                )}
              </Reveal>

              <Reveal variant="fade-up" delay={120} className="card">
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
                    社保欠缴的连带影响
                    <small>金额与资格双重耦合</small>
                  </div>
                  <div className="grid grid-3">
                    <Metric label="社保欠缴" value={yuan(profile.social_insurance_arrears)} sub="补缴后移除 D03" />
                    <Metric
                      label="可恢复分值"
                      value={`+${result.deduction_details
                        .filter((d) => d.item_id === "D03")
                        .reduce((s, d) => s + d.points, 0)}`}
                      sub="按 100% 修复估算"
                    />
                    <Metric
                      label="修复后得分（预计）"
                      value={
                        <AnimatedNumber
                          mode="spring"
                          value={Math.min(
                            100,
                            result.final_score +
                              result.deduction_details
                                .filter((d) => d.item_id === "D03")
                                .reduce((s, d) => s + d.points, 0)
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
            <CaseSummary profile={profile} action="开始推演" loading={loading} />
          )}
        </div>
      </div>
    </>
  );
}
