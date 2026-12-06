/**
 * 信用推演示意画布：滚动联结（清单 04）+ 固定叙事的组合。
 *
 * 数字全部来自本平台引擎对「演示档案」的真实计算结果（与产品截图同一份档案）：
 * 起评分 100 − 社保费欠缴 7 个月 × 5 分/月 = 65 分 → C 级 → 预计少获得退税 740.0 万。
 * 滚动时：分数下落、扣分项亮起、等级从 A 跌到 C、退税数字沉到 0 再翻出损失值。
 * prefers-reduced-motion 直接显示终态。
 */
import { useScrollProgress, useReducedMotion } from "../../motion";

const START_SCORE = 100;
const END_SCORE = 65;
const LOSS_WAN = 740; // 万元
const STEPS = [
  { label: "社保费欠缴", detail: "每月扣 5 分 × 7 个月" },
  { label: "扣 35 分", detail: "65 分，跌出 90 分退税门槛" },
  { label: "C 级", detail: "留抵退税资格直接归零" },
  { label: "预计少获得退税", detail: "740.0 万（期末留抵口径）" },
];

export function DeductionCanvas() {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const reduced = useReducedMotion();

  // 0~0.55 分数段：100 → 65；0.55~0.8 等级定格；0.8~1 损失金额翻出
  const scoreP = reduced ? 1 : Math.min(1, Math.max(0, progress / 0.55));
  const lossP = reduced ? 1 : Math.min(1, Math.max(0, (progress - 0.62) / 0.38));
  const score = reduced ? END_SCORE : Math.round(START_SCORE + (END_SCORE - START_SCORE) * scoreP);
  // 与 engine/credit.py 的 _resolve_grade 同口径：<40 D、<70 C、<90 B、>=90 A。
  const grade = score < 40 ? "D" : score < 70 ? "C" : score < 90 ? "B" : "A";
  const loss = Math.round(LOSS_WAN * lossP);
  const activeStep = reduced ? STEPS.length : Math.min(STEPS.length, Math.floor(progress / 0.25) + (progress > 0 ? 1 : 0));

  return (
    <div ref={ref} className="deduct-canvas" style={{ height: "240vh" }}>
      <div className="deduct-sticky">
        <div className="deduct-head">
          <span className="deduct-tag">滚动演示 · 演示档案 · 真实引擎口径</span>
        </div>

        <div className="deduct-stage">
          <div className="deduct-score">
            <span className="deduct-score-value">{score}</span>
            <span className="deduct-score-label">纳税信用得分</span>
            <span className={`deduct-grade${score < 90 ? " is-low" : ""}`}>{grade} 级</span>
          </div>

          <ol className="deduct-steps">
            {STEPS.map((s, i) => (
              <li key={s.label} className={i < activeStep ? " on" : ""}>
                <strong>{s.label}</strong>
                <span>{s.detail}</span>
              </li>
            ))}
          </ol>

          <div className="deduct-loss" data-on={loss > 0 || reduced ? "true" : "false"}>
            <span className="deduct-loss-label">预计少获得的留抵退税</span>
            <span className="deduct-loss-value">
              {loss > 0 ? `−${loss.toLocaleString("zh-CN")}.0` : "0"}
              <em>万</em>
            </span>
            <span className="deduct-loss-note">C 级不满足 90 分门槛，退税资格归零</span>
          </div>
        </div>

        <div className="deduct-rail" aria-hidden="true">
          <span className="deduct-rail-fill" style={{ transform: `scaleX(${reduced ? 1 : progress})` }} />
        </div>
      </div>
    </div>
  );
}
