import type { PathOption } from "../types";
import { yuan } from "./Field";
import { gradeBadgeClass } from "./GradeRing";

export function PathCard({
  path,
  recommended,
  maxAbsNet,
}: {
  path: PathOption;
  recommended: boolean;
  maxAbsNet: number;
}) {
  const pct = maxAbsNet > 0 ? Math.min(100, (Math.abs(path.net_cash) / maxAbsNet) * 100) : 0;
  return (
    <div className={`path${recommended ? " recommended" : ""}`}>
      <div className="path-head">
        <div className="path-name">
          <span className="path-id">{path.id}</span>
          {path.name}
          {recommended ? <span className="badge info">推荐</span> : null}
          {!path.feasible ? <span className="badge bad">不可行</span> : null}
        </div>
        <span className={gradeBadgeClass(path.final_grade)}>信用 {path.final_grade}</span>
      </div>

      <div className="path-nums">
        <div>
          <div className="path-num-label">补缴成本</div>
          <div className="path-num-value">{yuan(path.cost)}</div>
        </div>
        <div>
          <div className="path-num-label">可退税额</div>
          <div className="path-num-value">{yuan(path.refund)}</div>
        </div>
        <div>
          <div className="path-num-label">净现金流</div>
          <div className={`path-num-value ${path.net_cash >= 0 ? "pos" : "neg"}`}>{yuan(path.net_cash)}</div>
        </div>
        <div>
          <div className="path-num-label">预计用时</div>
          <div className="path-num-value">{path.timeline_days} 天</div>
        </div>
      </div>

      <div className="bar-track">
        <div className={`bar-fill ${path.net_cash > 0 ? "good" : "bad"}`} style={{ width: `${pct}%` }} />
      </div>

      {path.actions.length > 0 ? (
        <ul className="path-actions">
          {path.actions.map((a, i) => (
            <li key={i}>{a}</li>
          ))}
        </ul>
      ) : null}

      {path.notes.length > 0 ? (
        <div className="callout warn" style={{ marginTop: 12 }}>
          {path.notes.join("；")}
        </div>
      ) : null}
    </div>
  );
}
