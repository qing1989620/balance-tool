/**
 * 推演旅程：两段式。
 * 上半： JourneyPipeline —— 阶段轨 + 环形进度表 + 三段叙事（官网专用，
 *       替代通用的 StickyStory：那个右半边只有一个空心圆，大片纯色显得空）。
 * 下半：DeductionCanvas 滚动演示——分数从 100 跌到 65 的过程，
 *       数字全部来自演示档案的真实引擎结果（与产品截图同一档案）。
 */
import { DeductionCanvas } from "../components/DeductionCanvas";
import { JourneyPipeline } from "../components/JourneyPipeline";

const STEPS = [
  {
    tag: "第 01 步 · 建立档案",
    title: "记录影响测算的企业信息",
    body: "示例企业从事制造业，经营 6 年。期末和新增留抵税额均为 740 万元，进项构成比例为 100%。",
  },
  {
    tag: "第 02 步 · 核对信用",
    title: "为什么预计可退金额为零？",
    body: "在演示档案中，7 个月的欠缴记录合计扣 35 分，模拟得分为 65 分。该企业的模拟级别为 C 级，未满足信用级别条件。",
  },
  {
    tag: "第 03 步 · 比较方案",
    title: "补缴成本如何影响现金流？",
    body: "假设补缴后信用修复生效，且满足其他退税条件，预计退税额为 740 万元。扣除 5 万元补缴成本，本例的净现金流为 735 万元。",
  },
];

export function JourneySection() {
  return (
    <section className="portal-section portal-journey" id="journey">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">推演流程</p>
        <h2 className="portal-display">
          一次扣分，<em>怎样影响退税？</em>
        </h2>
        <p className="portal-section-sub">以下为模拟情形，信用修复与退税结果以主管税务机关认定为准。</p>
      </header>

      <JourneyPipeline steps={STEPS} />

      <DeductionCanvas />
    </section>
  );
}
