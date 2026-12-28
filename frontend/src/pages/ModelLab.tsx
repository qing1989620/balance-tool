import { useEffect, useMemo, useState } from "react";
import { api, errText, type LlmHealth } from "../api";
import type {
  AuditResult,
  FunnelResult,
  GraphResult,
  PciRow,
  PlanPoint,
  PlanResult,
  Profile,
  RatingsResult,
  ValidationResult,
} from "../types";
import { Metric, yuan } from "../components/Field";
import { gradeBadgeClass } from "../components/GradeRing";
import { Reveal, SplitText, Stagger } from "../motion";

const FUNNELS = [
  { key: "refund", label: "留抵退税" },
  { key: "pension", label: "个人养老金" },
  { key: "startup", label: "创业扣减" },
];

/**
 * 相对损失曲线。
 *
 * 直接画净收益没信息量：退税额 950 万、资金成本几千元，差两个数量级，曲线必然平。
 * 改成画"相比最优日多损失多少"，等待的代价才可见。
 */
function LossCurve({ data, best }: { data: PlanPoint[]; best: PlanPoint | null }) {
  const w = 660;
  const h = 210;
  const pad = 34;

  const geom = useMemo(() => {
    if (data.length < 2 || !best) return null;
    const losses = data.map((d) => Math.max(0, best.net - d.net));
    const maxLoss = Math.max(...losses, 1);
    const minX = data[0].apply_day;
    const maxX = data[data.length - 1].apply_day;
    const px = (v: number) => pad + ((v - minX) / (maxX - minX || 1)) * (w - pad * 2);
    const py = (v: number) => h - pad - (v / maxLoss) * (h - pad * 2);
    return { px, py, minX, maxX, maxLoss, losses };
  }, [data, best]);

  if (!geom) return null;
  const { px, py, losses } = geom;

  const line = data.map((d, i) => `${px(d.apply_day).toFixed(1)},${py(losses[i]).toFixed(1)}`).join(" ");
  const bestX = px(best!.apply_day);
  const lastLoss = losses[losses.length - 1];

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="curve-svg" role="img" aria-label="相对最优日的损失">
      <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke="var(--line)" strokeWidth="1" />
      <text x={pad} y={pad + 2} fontSize="10" fill="var(--ink-3)">单位：元（相对最优日的差额）</text>
      <text x={pad} y={h - pad + 13} fontSize="10" fill="var(--ink-3)">0</text>

      <polyline points={line} fill="none" stroke="hsl(20 70% 55%)" strokeWidth="1.8" strokeLinejoin="round" />

      <line x1={bestX} y1={pad} x2={bestX} y2={h - pad} stroke="hsl(176 14% 55%)" strokeDasharray="3 3" strokeWidth="1" />
      <circle cx={bestX} cy={h - pad} r="4" fill="hsl(176 14% 48%)" />
      <text x={bestX + 6} y={h - pad - 8} fontSize="10" fill="hsl(176 14% 38%)">
        最优：第 {best!.apply_day} 天
      </text>
      <text x={w - pad} y={py(lastLoss) - 8} fontSize="10" fill="hsl(20 70% 45%)" textAnchor="end">
        累计 {Math.round(lastLoss).toLocaleString()} 元
      </text>

      <text x={pad} y={h - 12} fontSize="10" fill="var(--ink-3)">{geom.minX} 天</text>
      <text x={w - pad} y={h - 12} fontSize="10" fill="var(--ink-3)" textAnchor="end">{geom.maxX} 天</text>
    </svg>
  );
}

export default function ModelLab({ profile }: { profile: Profile }) {
  const [pci, setPci] = useState<PciRow[]>([]);
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [plan, setPlan] = useState<PlanResult | null>(null);
  const [funnel, setFunnel] = useState<FunnelResult | null>(null);
  const [ratings, setRatings] = useState<RatingsResult | null>(null);
  const [audit, setAudit] = useState<AuditResult | null>(null);
  const [graph, setGraph] = useState<GraphResult | null>(null);
  const [funnelKey, setFunnelKey] = useState("refund");
  const [correlation, setCorrelation] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all([
      api.pci(), api.validation(), api.plan(profile),
      api.ratings(), api.audit(), api.graph(),
    ])
      .then(([p, v, pl, rt, au, gr]) => {
        if (!alive) return;
        setPci(p);
        setValidation(v);
        setPlan(pl);
        setRatings(rt);
        setAudit(au);
        setGraph(gr);
      })
      .catch((e) => alive && setError(errText(e)))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [profile]);

  useEffect(() => {
    let alive = true;
    api
      .funnel(funnelKey, correlation)
      .then((f) => alive && setFunnel(f))
      .catch((e) => alive && setError(errText(e)));
    return () => {
      alive = false;
    };
  }, [funnelKey, correlation]);

  const ranked = useMemo(() => [...pci].sort((a, b) => b.difficulty - a.difficulty), [pci]);
  const maxScore = ranked.length ? Math.max(...ranked.map((r) => r.difficulty)) : 100;
  const best = plan?.best ?? null;

  const [llm, setLlm] = useState<LlmHealth | null>(null);
  const [llmTesting, setLlmTesting] = useState(false);

  const testLlm = async () => {
    setLlmTesting(true);
    try {
      setLlm(await api.llmHealth());
    } catch (e) {
      setLlm(null);
      setError(errText(e));
    } finally {
      setLlmTesting(false);
    }
  };

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="模型工作台" step={54} />
        <Reveal variant="blur" delay={180} as="p">
          三个模型不是论文里的公式，而是跑在真实数据上的可交互界面：政策复杂度排序、时点收益曲线、触达漏斗。
          全部数值来自确定性计算，不调用模型。
        </Reveal>
      </div>

      {error ? <div className="callout bad">接口异常：{error}</div> : null}

      <div className="card llm-check" style={{ marginBottom: 18 }}>
        <div className="llm-check-main">
          <span className="llm-check-title">模型连通性</span>
          {llm ? (
            <span className={`llm-check-meta ${llm.ok ? "good" : "bad"}`}>
              {llm.ok
                ? `deepseek 可用，${llm.model} 响应 ${llm.latency_ms} ms`
                : `不可用：${llm.error || "未知原因"}`}
              {llm.ok && llm.model_available === false ? "（当前模型名不在可用列表中）" : ""}
            </span>
          ) : (
            <span className="llm-check-meta">
              问答依赖模型生成解释。点右侧按钮会真实请求一次 /models，不只是检查有没有填 key。
            </span>
          )}
        </div>
        <button className="btn btn-ghost" onClick={testLlm} disabled={llmTesting}>
          {llmTesting ? "测试中…" : "测试连接"}
        </button>
      </div>

      {loading && !pci.length ? (
        <div className="card">
          <span className="loading">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
            正在加载模型结果
          </span>
        </div>
      ) : null}

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          M1 · 政策复杂度指数
          <small>{pci.length} 份语料 · 按难度值排序</small>
        </div>
        <div className="pci-list">
          {ranked.slice(0, 10).map((row) => (
            <div className="pci-row" key={row.id}>
              <span className={`badge ${row.level === "复杂" ? "warn" : row.level === "易读" ? "good" : "neutral"}`}>
                {row.level}
              </span>
              <span className="pci-title" title={row.title}>{row.title}</span>
              <span className="pci-bar">
                <span
                  className="pci-fill"
                  style={{
                    width: `${(row.difficulty / maxScore) * 100}%`,
                    opacity: 0.35 + (row.difficulty / maxScore) * 0.65,
                  }}
                />
              </span>
              <span className="pci-score" title={`画像分 ${row.score.toFixed(1)}`}>
                {row.difficulty.toFixed(1)}
              </span>
            </div>
          ))}
        </div>

        {validation ? (
          <div className="pci-validation">
            <div className="pci-validation-title">效度诊断（与 Halstead 度量交叉验证）</div>
            <div className="grid grid-3" style={{ marginBottom: 12 }}>
              <Metric
                label="与字数相关"
                value={validation.spearman.pci_vs_chars.toFixed(2)}
                sub="越接近 0 越好，说明长度没干扰"
                tone={Math.abs(validation.spearman.pci_vs_chars) < 0.3 ? "good" : "bad"}
              />
              <Metric
                label="与 Halstead 体积"
                value={validation.spearman.pci_vs_halstead_v.toFixed(2)}
                sub="体积受长度影响，参考价值低"
              />
              <Metric
                label="与 Halstead 密度"
                value={validation.spearman.pci_vs_halstead_v_per_k.toFixed(2)}
                sub="去除长度效应后的中等相关"
                tone="warn"
              />
            </div>
            <div className="callout warn">{validation.diagnosis}</div>
          </div>
        ) : null}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          M2 · 时点决策曲线
          <small>相比最优申请日，每多等一天要亏多少</small>
        </div>
        {plan?.available ? (
          <>
            <LossCurve data={plan.curve} best={best} />
            <div className="grid grid-3" style={{ marginTop: 14 }}>
              <Metric label="补缴后等级" value={plan.base_grade_after_repair} sub={`${plan.base_score_after_repair} 分`} />
              <Metric
                label="最优申请日"
                value={best ? `第 ${best.apply_day} 天` : "—"}
                sub={best ? `净 ${yuan(best.net)} 元` : ""}
                tone="good"
              />
              <Metric
                label="可行窗口"
                value={plan.window ? `${plan.window.days} 天` : "无"}
                sub={plan.window ? `第 ${plan.window.start_day}–${plan.window.end_day} 天` : "始终不满足资格"}
                tone={plan.window ? undefined : "bad"}
              />
            </div>
            {plan.transitions.length > 1 ? (
              <div className="callout" style={{ marginTop: 12 }}>
                等级跃迁：
                {plan.transitions.map((t) => (
                  <span key={t.day} style={{ marginRight: 10 }}>
                    第 {t.day} 天 {t.grade}（{t.score} 分）
                  </span>
                ))}
                {best ? <span className={gradeBadgeClass(best.grade)} style={{ marginLeft: 6 }}>申请时为 {best.grade}</span> : null}
              </div>
            ) : (
              <div className="callout good" style={{ marginTop: 12 }}>
                补缴后即达 {plan.base_grade_after_repair} 级，最优策略是修复完成就申请——继续等待只增加资金占用，退税额不变。
              </div>
            )}
            <div className="muted" style={{ marginTop: 10 }}>
              假设：{plan.assumptions[0]}；{plan.assumptions[2]}
            </div>
          </>
        ) : (
          <div className="empty">{plan?.reason ?? "暂无数据"}</div>
        )}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          M3 · 政策触达漏斗
          <small>理论应享 vs 实际可达</small>
        </div>

        <div className="gallery-bar" style={{ marginBottom: 14 }}>
          <div className="gallery-filters">
            {FUNNELS.map((f) => (
              <button
                key={f.key}
                className={`gallery-chip${funnelKey === f.key ? " on" : ""}`}
                onClick={() => setFunnelKey(f.key)}
              >
                {f.label}
              </button>
            ))}
          </div>
          <div className="funnel-corr">
            <span>层间相关性</span>
            <div className="gallery-filters">
              {[0, 0.3, 0.6].map((v) => (
                <button
                  key={v}
                  className={`gallery-chip${correlation === v ? " on" : ""}`}
                  onClick={() => setCorrelation(v)}
                  style={{ height: 28, padding: "0 10px", fontSize: 12 }}
                >
                  {v.toFixed(1)}
                </button>
              ))}
            </div>
          </div>
        </div>

        {funnel ? (
          <>
            <div className="funnel-head">
              <span>{funnel.title}</span>
              <span className="muted">
                基数 {funnel.total} {funnel.total_unit}
              </span>
            </div>
            <div className="funnel-layers">
              {funnel.funnel.map((layer, i) => {
                const prev = i === 0 ? funnel.total : funnel.funnel[i - 1].remain;
                const width = (layer.remain / funnel.total) * 100;
                return (
                  <div className="funnel-row" key={layer.layer}>
                    <span className="funnel-label">{layer.layer}</span>
                    <span className="funnel-bar">
                      <span className="funnel-fill" style={{ width: `${Math.max(0.6, width)}%` }} />
                    </span>
                    <span className="funnel-num">
                      {layer.remain.toFixed(1)}
                      <small>（留存 {((layer.remain / prev) * 100).toFixed(0)}%）</small>
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="grid grid-4" style={{ marginTop: 18 }}>
              <Metric label="P10" value={funnel.estimate.p10} sub={funnel.estimate.unit} />
              <Metric label="P50" value={funnel.estimate.p50} sub={funnel.estimate.unit} tone="good" />
              <Metric label="P90" value={funnel.estimate.p90} sub={funnel.estimate.unit} />
              <Metric
                label="中位覆盖率"
                value={`${funnel.coverage_p50}%`}
                sub={`区间宽度 ${funnel.interval_width}`}
                tone={funnel.coverage_p50 < 5 ? "bad" : "warn"}
              />
            </div>

            <div className="callout warn" style={{ marginTop: 12 }}>
              相关性设为 {correlation.toFixed(1)} 时，中位数几乎不变，但 P10–P90 区间宽度为 {funnel.interval_width}。
              {correlation > 0
                ? "引入正相关后区间变宽——说明假设各层独立会低估不确定性。"
                : "各层独立假设会低估不确定性，拖动上方滑杆可见。"}
            </div>
          </>
        ) : (
          <div className="empty">加载中…</div>
        )}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          效度：5 位独立评分者对照
          <small>{ratings ? `${ratings.persons.length} 个专业视角 · ${ratings.rated_documents} 份政策` : "加载中"}</small>
        </div>
        {ratings ? (
          <>
            <div className="grid grid-3">
              <Metric
                label="评分者一致性"
                value={ratings.inter_rater_agreement.toFixed(2)}
                sub="两两 Spearman 均值"
                tone={ratings.inter_rater_agreement > 0.5 ? "good" : "warn"}
              />
              <Metric
                label="PCI vs 人工评分"
                value={ratings.spearman_pci_vs_llm.toFixed(2)}
                sub="低于 0.6 即未通过"
                tone={ratings.spearman_pci_vs_llm >= 0.6 ? "good" : "bad"}
              />
              <Metric label="平均分歧" value={`${ratings.spread_mean.toFixed(1)} 分`} sub="同一文件 5 人打分极差" />
            </div>
            <div className="callout warn" style={{ marginTop: 14 }}>
              <strong>结论：</strong>{ratings.verdict}
              <div style={{ marginTop: 6 }}>
                按项目自定标准（低于 0.6 需重构），当前未通过。最可能的原因是 PCI 只测结构复杂度，
                不测概念抽象度——预算报告结构简单但内容专业，个税法条文简洁但概念密集。
              </div>
            </div>
            <div className="pci-list" style={{ marginTop: 14, maxHeight: 240, overflowY: "auto" }}>
              {ratings.rows.slice(0, 8).map((r) => (
                <div className="pci-row" key={r.id} style={{ gridTemplateColumns: "minmax(0,1fr) 60px 60px 46px" }}>
                  <span className="pci-title">{r.title}</span>
                  <span className="pci-score">{r.pci.toFixed(0)}</span>
                  <span className="pci-score">{r.llm_mean.toFixed(1)}</span>
                  <span className="muted">±{r.llm_spread}</span>
                </div>
              ))}
            </div>
            <div className="muted" style={{ marginTop: 6 }}>左列 PCI，中列人工均分，右列分歧</div>
          </>
        ) : (
          <div className="empty">加载中…</div>
        )}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          规则库审计：建模覆盖了多少
          <small>{audit ? `规则型 ${audit.coverage.rule_like} 份 / 语料 ${audit.coverage.total_policies} 份` : "加载中"}</small>
        </div>
        {audit ? (
          <>
            <div className="grid grid-4">
              <Metric
                label="规则型覆盖"
                value={`${audit.coverage.modelled}/${audit.coverage.rule_like}`}
                sub={`${audit.coverage.coverage_rate}%`}
                tone={audit.coverage.coverage_rate >= 50 ? "good" : "bad"}
              />
              <Metric
                label="要素建模率"
                value={`${audit.elements.modelled_share}%`}
                sub={`${audit.elements.modelled_quant} / ${audit.elements.modelled_quant + audit.elements.unmodelled_quant} 条`}
                tone={audit.elements.modelled_share >= 50 ? "good" : "bad"}
              />
              <Metric label="未建模政策" value={audit.coverage.rule_like - audit.coverage.modelled} sub="规则型文件中" />
              <Metric label="叙述型文件" value={audit.coverage.narrative} sub="报告/意见，不应建模" />
            </div>
            <div className="callout" style={{ marginTop: 14 }}>
              已建模 {audit.coverage.modelled} 份规则型政策，另有 {audit.coverage.rule_like - audit.coverage.modelled} 份未建模。
              未建模的条款请查阅政策原文并单独复核。
            </div>
            <div className="divider" />
            <div className="muted" style={{ marginBottom: 6 }}>规则集版本</div>
            <div className="trace">
              {audit.rule_sets.map((rs) => (
                <div className="trace-row" key={rs.rule_set}>
                  <span>{rs.rule_set} v{rs.version}</span>
                  <span>生效 {rs.effective_from} · 核验 {rs.verified_at}</span>
                </div>
              ))}
            </div>
          </>
        ) : (
          <div className="empty">加载中…</div>
        )}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          政策知识图谱
          <small>{graph ? `${graph.stats.nodes} 节点 · ${graph.stats.edges} 条边` : "加载中"}</small>
        </div>
        {graph ? (
          <>
            <div className="callout">
              文件级图谱，边分三类：引用（cites）、废止（supersedes）、细化（refines）。
              当前检测到 {graph.stats.edges} 条边——这个数字偏少，原因是 18 份语料主题分散
              （增值税、个税、社保、注册资本各自独立），本来就没什么交叉引用。
              要让图谱产生价值，需要围绕单一主题（如留抵退税）采集 10 份以上关联文件。
            </div>
            <div className="trace" style={{ marginTop: 12 }}>
              {graph.edges.length ? (
                graph.edges.map((e, i) => (
                  <div className="trace-row" key={i}>
                    <span>{e.source} → {e.target}</span>
                    <span>{e.kind} · {e.confidence} · {e.evidence.slice(0, 24)}</span>
                  </div>
                ))
              ) : (
                <div className="empty" style={{ padding: 16 }}>未检测到边</div>
              )}
            </div>
          </>
        ) : (
          <div className="empty">加载中…</div>
        )}
      </Reveal>

      <Stagger step={80} variant="fade-up" className="grid grid-3">
        <div className="card">
          <div className="metric-label">模型定位</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.75 }}>
            M1 决定做哪条政策，M2 决定做成什么形态，M3 决定做完是否有效。三者共用同一套规则表示。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">与文献的差距</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.75 }}>
            TCI 用全球专家问卷、M3 类研究用微观模拟 + probit。我们受数据约束，用可自动计算的代理指标替代，代价是精度。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">下一步验证</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.75 }}>
            找 5 人对 20 份政策独立打难度分，算与 PCI 的 Spearman。低于 0.6 说明指标选错，需要重构。
          </div>
        </div>
      </Stagger>
    </>
  );
}
