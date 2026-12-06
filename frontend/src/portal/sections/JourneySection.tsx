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
    tag: "第 01 步 · 只填四个数",
    title: "不动真实涉税数据，也算得出来",
    body: "选行业、经营年限、起评分档，勾上扣分项，填期末留抵与进项构成比例——不需要企业名称、税号、任何申报明细。",
  },
  {
    tag: "第 02 步 · 先看扣在哪",
    title: "「65 分」没有意义，少的钱才有意义",
    body: "信用体检逐项列出扣分依据、条款与修复比例；福利影响把每一项扣分折算成预计少获得的留抵退税。",
  },
  {
    tag: "第 03 步 · 三条路摆出来",
    title: "选净现金流最大的那条",
    body: "不修复直接申请、即时补缴按 100% 修复、补缴加分跨过 70 分门槛——每条路的成本、可退税额、净现金流与天数并排对比。",
  },
];

export function JourneySection() {
  return (
    <section className="portal-section portal-journey" id="journey">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">推演旅程</p>
        <h2 className="portal-display">
          从「不知道扣在哪」到<em>选对路径</em>
        </h2>
        <p className="portal-section-sub">往下滚动，跟着一次真实推演走完三步，再看分数是怎么跌下去的。</p>
      </header>

      <JourneyPipeline steps={STEPS} />

      <DeductionCanvas />
    </section>
  );
}
