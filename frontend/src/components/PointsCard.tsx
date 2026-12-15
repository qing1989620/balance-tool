import type { QaPointsDto } from "../api";

function fmtExpire(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function PointsCard({
  points,
  onRefresh,
  onClaim,
  claiming = false,
}: {
  points: QaPointsDto | null;
  onRefresh?: () => void;
  onClaim?: () => void;
  claiming?: boolean;
}) {
  const daily = points?.daily_grant ?? 150;
  const days = points?.expire_days ?? 7;
  const value = points?.daily_value_cny ?? 0.3;
  return (
    <div className="card points-card">
      <div className="points-card-head">
        <div>
          <div className="card-title" style={{ marginBottom: 4 }}>我的问答积分</div>
          <p className="muted" style={{ margin: 0, fontSize: 13 }}>
            每日可领 {daily} 积分，{days} 天有效；{daily} 积分 ≈ ¥{value.toFixed(2)} 模型成本。
          </p>
        </div>
        {onRefresh ? (
          <button className="btn btn-ghost points-refresh" onClick={onRefresh} type="button">
            刷新
          </button>
        ) : null}
      </div>

      <div className="points-card-balance-row">
        <div className="points-card-balance">
          <strong>{points?.balance ?? "—"}</strong>
          <span className="muted">可用积分</span>
        </div>
        {onClaim && points?.can_claim_today ? (
          <button className="btn points-claim" onClick={onClaim} disabled={claiming} type="button">
            {claiming ? "领取中…" : `领取今日 ${daily} 积分`}
          </button>
        ) : points?.claimed_today ? (
          <span className="badge good points-claimed">今日已领取</span>
        ) : null}
      </div>

      <p className="muted" style={{ margin: 0, fontSize: 12 }}>
        {points?.next_expire_at ? `最近一批将于 ${fmtExpire(points.next_expire_at)} 过期` : "暂无即将过期的积分"}
      </p>
    </div>
  );
}
