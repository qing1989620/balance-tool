/**
 * 推演旅程：固定式滚动叙事（清单 05）。
 *
 * 三步来自演示案例的真实流程：填四个数 → 看扣在哪/少拿多少 → 三条路选净现金流。
 * 视觉直接用现成的 StickyStory——它的三枚节点（信用/退税/现金流）与旅程天然同构，
 * 且内部已处理 prefers-reduced-motion（直接定格在完成态）。
 */
import { StickyStory, type StoryStep } from "../../motion";

const STEPS: StoryStep[] = [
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
        <h2>
          从「不知道扣在哪」到<em>选对路径</em>
        </h2>
        <p className="portal-section-sub">往下滚动，跟着一次真实推演走完三步。</p>
      </header>

      <StickyStory steps={STEPS} />
    </section>
  );
}
