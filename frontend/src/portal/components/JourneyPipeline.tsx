/**
 * 推演旅程的固定式叙事面板（官网专用，替代通用的 StickyStory）。
 *
 * 原来的 StickyStory 右半边只有一个 340px 的空心圆环，1440 屏上四周全是纯色，
 * 于是整段旅程看起来"空 + 单调"。这里改成一块真正的仪表：
 *   · 顶部：01 输入 → 02 体检 → 03 决策 的阶段轨，金色进度条随滚动推进；
 *   · 左侧：三段叙事文字（原来的 STEPS）；
 *   · 右侧：环形进度表 + 当前阶段的产出物（四个数 / 65 分 / 三条路）+ 三段明细；
 *   · 底部：三条口径说明，把视口下缘的空白也填掉。
 *
 * 数字只复用页面上已有的演示档案结论（65 分、C 级、每月 5 分 × 7 个月），
 * 不新造任何业务数值。
 */
import { useScrollProgress, useReducedMotion } from "../../motion";
import type { StoryStep } from "../../motion";

interface Stage {
  no: string;
  name: string;
  out: string;
  unit: string;
  note: string;
}

const STAGES: Stage[] = [
  { no: "01", name: "输入", out: "四个数", unit: "", note: "行业 · 经营年限 · 起评分档 · 扣分项" },
  { no: "02", name: "体检", out: "65", unit: "分", note: "C 级 · 社保费欠缴每月扣 5 分 × 7 个月" },
  { no: "03", name: "决策", out: "三条路", unit: "", note: "直接申请 / 即时补缴 100% 修复 / 跨门槛加分" },
];

const META = [
  "口径 · 国家税务总局公告 2025 年第 12 号",
  "引擎 · 确定性规则，算术不经过大模型",
  "可核验 · 每一步都能翻回政策原文",
];

const RADIUS = 78;
const CIRC = 2 * Math.PI * RADIUS;

export function JourneyPipeline({ steps }: { steps: StoryStep[] }) {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const reduced = useReducedMotion();

  const n = STAGES.length;
  const p = reduced ? 1 : progress;
  const raw = p * n;
  const active = Math.min(n - 1, Math.max(0, Math.floor(raw)));
  const stage = STAGES[active];

  return (
    <div ref={ref} className="jny" style={{ height: `${n * 84}vh` }}>
      <div className="jny-sticky">
        {/* 阶段轨：三格 + 金色进度条 */}
        <ol className="jny-rail">
          {STAGES.map((s, i) => (
            <li key={s.no} className={i === active ? "on" : i < active ? "done" : ""}>
              <span className="jny-rail-no">{s.no}</span>
              <span className="jny-rail-name">{s.name}</span>
            </li>
          ))}
          <span className="jny-rail-fill" style={{ transform: `scaleX(${p})` }} aria-hidden="true" />
        </ol>

        <div className="jny-main">
          <div className="jny-copy">
            {steps.map((s, i) => (
              <div
                key={s.title}
                className={`jny-step${i === active ? " active" : ""}${i < active ? " done" : ""}`}
              >
                <span className="jny-step-no">{String(i + 1).padStart(2, "0")}</span>
                <div>
                  <div className="jny-step-tag">{s.tag}</div>
                  <div className="jny-step-title">{s.title}</div>
                  <div className="jny-step-body">{s.body}</div>
                </div>
              </div>
            ))}
          </div>

          <div className="jny-panel">
            <div className="jny-panel-head">
              <span className="jny-panel-kicker">推演过程</span>
              <span className="jny-panel-tag">演示档案 · 真实引擎口径</span>
            </div>

            <div className="jny-gauge">
              <svg viewBox="0 0 200 200" aria-hidden="true">
                <circle className="jny-gauge-ticks" cx="100" cy="100" r="94" />
                <circle className="jny-gauge-track" cx="100" cy="100" r={RADIUS} />
                <circle
                  className="jny-gauge-bar"
                  cx="100"
                  cy="100"
                  r={RADIUS}
                  style={{
                    strokeDasharray: CIRC,
                    strokeDashoffset: CIRC * (1 - Math.min(1, Math.max(0, p))),
                  }}
                />
              </svg>
              <div className="jny-gauge-core">
                <span className="jny-gauge-out">
                  {stage.out}
                  {stage.unit && <em>{stage.unit}</em>}
                </span>
                <span className="jny-gauge-name">第 {stage.no} 步 · {stage.name}</span>
              </div>
            </div>

            <ol className="jny-stages">
              {STAGES.map((s, i) => (
                <li key={s.no} className={i === active ? "on" : i < active ? "done" : ""}>
                  <span className="jny-stage-no">{s.no}</span>
                  <div className="jny-stage-text">
                    <span className="jny-stage-name">{s.name}</span>
                    <span className="jny-stage-note">{s.note}</span>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>

        <ul className="jny-meta">
          {META.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
