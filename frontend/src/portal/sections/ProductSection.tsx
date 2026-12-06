/**
 * 产品实况：真实界面截图卡（横向滚动 + 吸附）。
 *
 * 四张截图全部来自本平台真实运行画面（本地起后端、注入演示档案、
 * 真实引擎算出的结果后截图，截完即删临时账号）——不是设计稿、不是示意图。
 */
import { HorizontalScroll } from "../../motion";

const SHOTS = [
  {
    image: "/screenshots/app-dashboard.png",
    title: "决策总览",
    desc: "信用等级、预计可退税额、三条路径的净现金流，登录后一屏看完。",
    look: "看「信用体检 65 分」与「预计现金流 7,350,000」",
  },
  {
    image: "/screenshots/app-credit.png",
    title: "信用体检",
    desc: "每一项扣分都带规则与条款出处，右侧直接换算成「预计少获得的退税」。",
    look: "看「社保费欠缴 −35 分 → 740.0 万」",
  },
  {
    image: "/screenshots/app-refund.png",
    title: "退税测算",
    desc: "按现行公告口径分档计算可退金额，进项构成比例单独列出。",
    look: "看资格判定与金额的分档依据",
  },
  {
    image: "/screenshots/app-decision.png",
    title: "联合决策",
    desc: "不修复、即时补缴、补缴加分跨门槛——三条路的净现金流并排对比。",
    look: "看推荐路径与所需天数",
  },
] as const;

export function ProductSection() {
  return (
    <section className="portal-section portal-product" id="product">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">产品实况</p>
        <h2 className="portal-display">
          真实界面，<em>真实引擎</em>输出
        </h2>
        <p className="portal-section-sub">
          以下截图来自平台当前版本的运行画面，数据为演示档案经确定性引擎计算的结果。
        </p>
      </header>

      <HorizontalScroll className="portal-hscroll">
        {SHOTS.map((s) => (
          <figure className="portal-shot-card portal-reveal" key={s.title}>
            <img src={s.image} alt={`${s.title}界面截图`} loading="lazy" />
            <figcaption>
              <strong>{s.title}</strong>
              <span>{s.desc}</span>
              <em>{s.look}</em>
            </figcaption>
          </figure>
        ))}
      </HorizontalScroll>
    </section>
  );
}
