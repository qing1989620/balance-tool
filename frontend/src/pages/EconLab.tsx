/**
 * 经济学工作台：把 2026 年文献里的曲线与公式接到平台上。
 *
 * 每条曲线都带文献出处与「不可直接外推」的标注——这是这一页最重要的设计约束。
 * 所有图形均为手写 SVG，复用现有的设计令牌与动效。
 */
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { EconResult } from "../types";
import { Reveal, Stagger } from "../motion";

type Pt = { x: number; y: number };

function LineChart({
  series,
  xLabel,
  yLabel,
  height = 210,
  marker,
}: {
  series: { name: string; points: Pt[]; color: string }[];
  xLabel: string;
  yLabel: string;
  height?: number;
  marker?: { x: number; label: string };
}) {
  const w = 660;
  const h = height;
  const pad = 36;
  const all = series.flatMap((s) => s.points);
  if (all.length < 2) return <div className="empty">暂无数据</div>;

  const xs = all.map((p) => p.x);
  const ys = all.map((p) => p.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys, 0);
  const maxY = Math.max(...ys, 0.0001);
  const px = (v: number) => pad + ((v - minX) / (maxX - minX || 1)) * (w - pad * 2);
  const py = (v: number) => h - pad - ((v - minY) / (maxY - minY || 1)) * (h - pad * 2);

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="curve-svg" role="img" aria-label={yLabel}>
      <line x1={pad} y1={h - pad} x2={w - pad} y2={h - pad} stroke="var(--line)" strokeWidth="1" />
      <line x1={pad} y1={pad} x2={pad} y2={h - pad} stroke="var(--line)" strokeWidth="1" />
      <text x={pad} y={pad - 8} fontSize="10" fill="var(--ink-3)">{yLabel}</text>
      <text x={w - pad} y={h - 10} fontSize="10" fill="var(--ink-3)" textAnchor="end">{xLabel}</text>
      {series.map((s) => (
        <polyline
          key={s.name}
          points={s.points.map((p) => `${px(p.x).toFixed(1)},${py(p.y).toFixed(1)}`).join(" ")}
          fill="none"
          stroke={s.color}
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
      ))}
      {marker && (
        <>
          <line
            x1={px(marker.x)} y1={pad} x2={px(marker.x)} y2={h - pad}
            stroke="hsl(20 70% 50%)" strokeDasharray="3 3" strokeWidth="1"
          />
          <text x={px(marker.x) + 5} y={pad + 10} fontSize="10" fill="hsl(20 65% 40%)">
            {marker.label}
          </text>
        </>
      )}
      {series.length > 1 && (
        <g>
          {series.map((s, i) => (
            <text key={s.name} x={pad + 8 + i * 96} y={pad + 10} fontSize="10" fill={s.color}>
              ● {s.name}
            </text>
          ))}
        </g>
      )}
    </svg>
  );
}

function Citation({ citations, caveats }: { citations: string[]; caveats: string[] }) {
  return (
    <details className="econ-source">
      <summary>文献依据与适用边界</summary>
      <p className="muted">依据：{citations.join("；")}</p>
      <ul className="muted">
        {caveats.map((c) => <li key={c}>{c}</li>)}
      </ul>
    </details>
  );
}

function Segmented<T extends string | number>({
  options,
  value,
  onChange,
}: {
  options: { label: string; value: T }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className="seg-group">
      {options.map((o) => (
        <button
          key={String(o.value)}
          className={`seg-btn${value === o.value ? " active" : ""}`}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export default function EconLab() {
  const [elasticity, setElasticity] = useState(0.79);
  const [penalty, setPenalty] = useState(1.5);
  const [group, setGroup] = useState("small");
  const [salience, setSalience] = useState(0.6);
  const [laffer, setLaffer] = useState<EconResult | null>(null);
  const [cycle, setCycle] = useState<EconResult | null>(null);
  const [adoption, setAdoption] = useState<EconResult | null>(null);
  const [sal, setSal] = useState<EconResult | null>(null);
  const [pv, setPv] = useState<EconResult | null>(null);
  const [drag, setDrag] = useState<EconResult | null>(null);
  const [fee, setFee] = useState<EconResult | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    Promise.all([
      api.laffer(elasticity),
      api.complianceCycle({ penalty }),
      api.adoption(group),
      api.salience(salience),
      api.refundPV({ amount: 1_000_000, age_years: 3, loss_status: true }),
      api.fiscalDrag({ income: 300_000, growth: 0.05 }),
      api.complexityFee({ score: 68.9, base: 1_000_000 }),
    ])
      .then(([a, b, c, d, e, f, g]) => {
        if (!alive) return;
        setLaffer(a); setCycle(b); setAdoption(c); setSal(d); setPv(e); setDrag(f); setFee(g);
        setError("");
      })
      .catch((e: unknown) => {
        if (alive) setError(e instanceof Error ? e.message : String(e));
      });
    return () => { alive = false; };
  }, [elasticity, penalty, group, salience]);

  const lafferSeries = useMemo(
    () => laffer ? [{
      name: "税收收入",
      color: "hsl(176 42% 42%)",
      points: laffer.curve.map((p: any) => ({ x: p.tax_rate, y: p.revenue })),
    }] : [],
    [laffer]
  );

  const cycleSeries = useMemo(() => {
    if (!cycle) return [];
    const t = cycle.trajectory as any[];
    return [
      { name: "诚实纳税人占比", color: "hsl(176 42% 42%)", points: t.map((p) => ({ x: p.step, y: p.honest_share })) },
      { name: "稽查单位占比", color: "hsl(20 70% 52%)", points: t.map((p) => ({ x: p.step, y: p.audit_share })) },
    ];
  }, [cycle]);

  const adoptionSeries = useMemo(
    () => adoption ? [{
      name: `${group === "small" ? "小微" : group === "large" ? "大型" : "中型"}主体`,
      color: "hsl(176 42% 42%)",
      points: adoption.curve.map((p: any) => ({ x: p.day, y: p.adoption })),
    }] : [],
    [adoption, group]
  );

  if (error) return <div className="callout bad">加载失败：{error}</div>;

  return (
    <>
      <div className="page-head">
        <h2>经济学工作台</h2>
        <p className="muted">
          把 2026 年政策与经济学文献的曲线、公式和行为机制接入平台。
          所有数值由确定性引擎计算，模型不参与；每条曲线都标注文献与外推边界。
        </p>
      </div>

      <Stagger step={55} variant="fade">
        <div className="grid grid-3">
          <div className="card">
            <div className="card-title">拉弗曲线与税收弹性</div>
            <Segmented
              value={elasticity}
              onChange={setElasticity}
              options={[{ label: "ε=0.4", value: 0.4 }, { label: "ε=0.79（跨国均值）", value: 0.79 }, { label: "ε=1.2", value: 1.2 }]}
            />
            {laffer && (
              <>
                <LineChart
                  series={lafferSeries}
                  xLabel="税率 τ"
                  yLabel="税收收入 R(τ)"
                  marker={{ x: laffer.peak_tax_rate, label: `峰值 τ*=${(laffer.peak_tax_rate * 100).toFixed(1)}%` }}
                />
                <p className="muted">
                  当前税率 13% 处在{laffer.position}；峰值收入 {Number(laffer.peak_revenue).toLocaleString()} 元。
                  公式：τ* = 1 / (1 + ε)。
                </p>
                <Citation citations={laffer.policy_citations} caveats={laffer.caveats} />
              </>
            )}
          </div>

          <div className="card">
            <div className="card-title">稽查—遵从周期</div>
            <Segmented
              value={penalty}
              onChange={setPenalty}
              options={[{ label: "罚率 0.5", value: 0.5 }, { label: "罚率 1.5", value: 1.5 }, { label: "罚率 3.0", value: 3.0 }]}
            />
            {cycle && (
              <>
                <LineChart series={cycleSeries} xLabel="演化步数" yLabel="群体占比" />
                <p className="muted">
                  稽查内点基准 {cycle.benchmark_audit_share}，作弊内点基准 {cycle.benchmark_cheating_share}。
                  该点是周期中心，**不是稳定均衡**。
                </p>
                <Citation citations={cycle.policy_citations} caveats={cycle.caveats} />
              </>
            )}
          </div>

          <div className="card">
            <div className="card-title">政策采纳 S 曲线</div>
            <Segmented
              value={group}
              onChange={setGroup}
              options={[{ label: "小微", value: "small" }, { label: "中型", value: "medium" }, { label: "大型", value: "large" }]}
            />
            {adoption && (
              <>
                <LineChart series={adoptionSeries} xLabel="天数" yLabel="累计采纳率 F(t)" />
                <p className="muted">
                  半数采纳第 {adoption.t_half} 天，八成采纳第 {adoption.t_80} 天。
                  公式：F(t) = 1 / (1 + e^(−k(t−t₀)))。
                </p>
                <Citation citations={adoption.policy_citations} caveats={adoption.caveats} />
              </>
            )}
          </div>
        </div>

        <div className="grid grid-3">
          <div className="card">
            <div className="card-title">显著性 → 知晓概率</div>
            <Segmented
              value={salience}
              onChange={setSalience}
              options={[{ label: "低 0.2", value: 0.2 }, { label: "中 0.6", value: 0.6 }, { label: "高 0.9", value: 0.9 }]}
            />
            {sal && (
              <>
                <div className="econ-big">{(sal.probability * 100).toFixed(1)}%</div>
                <p className="muted">
                  显著度 {sal.salience} → 知晓概率 {sal.probability}。
                  这是 M3 漏斗「知晓率」层的可干预入口：卡片置顶、数字加粗、推送时机都会改变 s。
                </p>
                <Citation citations={sal.policy_citations} caveats={sal.caveats} />
              </>
            )}
          </div>

          <div className="card">
            <div className="card-title">退税现值的实现率</div>
            {pv && (
              <>
                <div className="econ-big">{(pv.realization_ratio * 100).toFixed(1)}%</div>
                <p className="muted">
                  名义 100 万元、亏损状态、企业年龄 3 年：已实现现值 {Number(pv.present_value).toLocaleString()} 元，
                  实现风险率 h={pv.realization_hazard}。
                </p>
                <Citation citations={pv.policy_citations} caveats={pv.caveats} />
              </>
            )}
          </div>

          <div className="card">
            <div className="card-title">财政拖累与复杂度费</div>
            {drag && fee && (
              <>
                <p>
                  年收入 30 万、涨薪 5%：有效税率由 {(drag.effective_rate_before * 100).toFixed(2)}%
                  升至 {(drag.effective_rate_after * 100).toFixed(2)}%，拖累 +{(drag.drag * 100).toFixed(2)} 个百分点。
                </p>
                <p className="muted">
                  以 PCI 68.9 的留抵退税公告为例，复杂度费机制示意值 {Number(fee.fee).toLocaleString()} 元
                  （λ=0.001，仅作机制演示，不是费率建议）。
                </p>
                <Citation citations={[...drag.policy_citations, ...fee.policy_citations]} caveats={[...drag.caveats, ...fee.caveats]} />
              </>
            )}
          </div>
        </div>
      </Stagger>

      <Reveal>
        <div className="callout warn">
          <strong>为什么这一页的每条曲线都有「适用边界」？</strong>
          因为跨国税收弹性均值不能直接当中国小微企业的参数，内点基准不是稳定均衡，
          复杂度费也没有中国校准数据。把这些限制写出来，才不会把文献机制误用成结论。
        </div>
      </Reveal>
    </>
  );
}
