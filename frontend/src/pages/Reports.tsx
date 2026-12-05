/**
 * 报表：月度 / 年度。
 *
 * 数据来自"保存本次测算"写下的快照，不实时重算——
 * 档案一改，历史结论就会被重写，报表会自相矛盾。
 * 没有快照的月份留空，不插值、不补零，避免"看起来每个月都算过"。
 */
import { useCallback, useEffect, useState } from "react";
import { api, errText } from "../api";
import type { Profile, ReportAggregate } from "../types";
import { wan, yuan } from "../components/Field";
import { Reveal, SplitText } from "../motion";

export default function Reports({ profile }: { profile: Profile }) {
  const thisYear = new Date().getFullYear();
  const [year, setYear] = useState(thisYear);
  const [annual, setAnnual] = useState<ReportAggregate | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      setAnnual(await api.annual(year));
    } catch (e) {
      setError(errText(e));
    }
  }, [year]);

  useEffect(() => {
    void load();
  }, [load]);

  const saveNow = async () => {
    setSaving(true);
    setSavedMsg("");
    setError("");
    try {
      const r = await api.saveSnapshot(profile);
      setSavedMsg(`已保存 ${r.period} 的测算结论（等级 ${r.grade}）`);
      await load();
    } catch (e) {
      setError(errText(e));
    } finally {
      setSaving(false);
    }
  };

  const months = annual?.months ?? [];
  const summary = annual?.summary;

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="月度与年度报表" step={54} />
        <Reveal variant="blur" delay={150} as="p">
          把每次测算的结论存档，按月排出来看趋势。报表只统计已保存的月份，
          没保存的留空——不插值，也不拿今天的档案去倒推上个月。
        </Reveal>
      </div>

      <div className="rep-toolbar">
        <div className="tl-seg">
          {[thisYear - 1, thisYear].map((y) => (
            <button key={y} className={`tl-seg-btn${year === y ? " on" : ""}`} onClick={() => setYear(y)}>
              {y} 年
            </button>
          ))}
        </div>
        <div className="rep-actions">
          <button className="btn" onClick={saveNow} disabled={saving}>
            {saving ? "保存中…" : "保存本次测算"}
          </button>
          <span className="muted">把当前档案跑一遍引擎，结论存进本月</span>
        </div>
      </div>

      {error ? <div className="callout bad">报表加载失败：{error}</div> : null}
      {savedMsg ? <div className="callout good">{savedMsg}</div> : null}

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          年度汇总 · {year}
          <small>
            已保存 {summary?.saved_months ?? 0} 个月 · 平均得分 {summary?.avg_score ?? "—"}
          </small>
        </div>

        {summary && summary.saved_months > 0 ? (
          <div className="rep-cards">
            <div className="rep-card">
              <span>最新等级</span>
              <strong>{annual?.latest?.grade ?? "—"}</strong>
              <em>{annual?.latest?.final_score ?? "—"} 分</em>
            </div>
            <div className="rep-card">
              <span>较上次得分</span>
              <strong className={cls(annual?.score_change)}>
                {annual?.score_change === null || annual?.score_change === undefined
                  ? "—"
                  : `${annual.score_change > 0 ? "+" : ""}${annual.score_change}`}
              </strong>
              <em>分</em>
            </div>
            <div className="rep-card">
              <span>最新预计可退</span>
              <strong>{wan(annual?.total_refundable_latest ?? 0)}</strong>
              <em>资格月 {summary.eligible_months} 个</em>
            </div>
            <div className="rep-card">
              <span>最新预计福利损失</span>
              <strong className="warn">{wan(annual?.total_estimated_loss_latest ?? 0)}</strong>
              <em>估算值</em>
            </div>
            <div className="rep-card">
              <span>最佳月份</span>
              <strong>{summary.best_month?.period ?? "—"}</strong>
              <em>{summary.best_month?.final_score ?? "—"} 分</em>
            </div>
            <div className="rep-card">
              <span>最差月份</span>
              <strong>{summary.worst_month?.period ?? "—"}</strong>
              <em>{summary.worst_month?.final_score ?? "—"} 分</em>
            </div>
          </div>
        ) : (
          <div className="callout">
            {year} 年还没有保存过测算。点右上角「保存本次测算」，或先去总览页跑一遍。
          </div>
        )}
      </Reveal>

      <Reveal variant="fade-up" className="card">
        <div className="card-title">
          月度明细 · {year}
          <small>同一月份多次保存时取最后一次</small>
        </div>
        <table className="tbl rep-tbl">
          <thead>
            <tr>
              <th>月份</th>
              <th>等级</th>
              <th className="num">得分</th>
              <th className="num">预计可退</th>
              <th className="num">预计福利损失</th>
              <th>退税资格</th>
              <th className="num">保存次数</th>
            </tr>
          </thead>
          <tbody>
            {months.map((m) => (
              <tr key={m.period} className={m.saved ? "" : "rep-empty-row"}>
                <td>{m.period}</td>
                <td>{m.saved ? m.grade : "—"}</td>
                <td className="num">{m.saved ? m.final_score : "—"}</td>
                <td className="num">{m.saved ? `${yuan(m.refundable ?? 0)}` : "—"}</td>
                <td className="num">{m.saved ? `${yuan(m.estimated_loss ?? 0)}` : "—"}</td>
                <td>
                  {m.saved ? (
                    <span className={m.refund_eligible ? "badge good" : "badge bad"}>
                      {m.refund_eligible ? "满足" : "不满足"}
                    </span>
                  ) : (
                    <span className="muted">未保存</span>
                  )}
                </td>
                <td className="num">{m.saves || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted" style={{ fontSize: 11, lineHeight: 1.7, marginTop: 10 }}>
          {annual?.note} 所有金额为按现行规则推算的预计值，最终以主管税务机关核定为准。
        </p>
      </Reveal>
    </>
  );
}

function cls(change: number | null | undefined): string {
  if (change === null || change === undefined || change === 0) return "";
  return change > 0 ? "good" : "bad";
}
