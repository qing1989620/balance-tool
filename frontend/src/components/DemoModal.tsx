/**
 * 演示案例弹窗。
 *
 * 为什么需要：未注册访客看不到任何测算结果（业务页有建档门禁，且不放示例数据），
 * 于是「这个工具到底能干什么」只能靠讲。弹窗用三步把流程走一遍，
 * 数字全部标注为「演示示例」——不是真实企业数据，也不写进任何档案。
 */
import { useEffect } from "react";

export interface DemoStep {
  no: string;
  title: string;
  scene: string;
  actions: string[];
  output: string;
}

export const DEMO_STEPS: DemoStep[] = [
  {
    no: "01",
    title: "填 4 个数，不动真实涉税数据",
    scene:
      "某制造业小企业，年营业额 3000 万元。老板只知道「去年社保晚缴了几个月」，说不清这会带来什么后果。",
    actions: [
      "选行业（制造业）、经营年限、起评分档（信息齐全 = 100 分）",
      "勾选扣分项：社保费欠缴 7 个月",
      "填期末留抵税额与进项构成比例",
    ],
    output: "不需要企业名称、税号、任何申报明细——算得出来，也不涉及敏感数据。",
  },
  {
    no: "02",
    title: "先看扣在哪，再看少拿多少",
    scene: "系统算出信用得分 65 分、C 级。但「65 分」对老板没有意义。",
    actions: [
      "信用体检：逐项列出扣分依据、条款与修复比例",
      "福利影响：把每一项扣分折算成「预计少获得的留抵退税」",
      "提示：C 级不满足 A/B 级门槛，退税资格直接归零",
    ],
    output: "同一件事被翻译成钱：社保欠缴这一项，预计影响退税额约 1000 万元量级。",
  },
  {
    no: "03",
    title: "三条路摆出来，选净现金流最大的",
    scene: "知道损失之后，真正的问题是「先补缴还是先申请」。",
    actions: [
      "路径一：不修复，直接申请（等级不够，退不了）",
      "路径二：即时补缴，3 日内纠正可按 100% 修复扣分",
      "路径三：补缴 + 连续守信加分，跨过 70 分门槛后再申请",
    ],
    output: "系统给出每条路的成本、可退税额、净现金流与所需天数，并标出推荐路径。",
  },
];

const BOUNDARIES = [
  "不算算术的是模型：所有数值由确定性引擎计算，模型只负责解释",
  "不碰真实涉税数据：不接电子税务局，不申请乐企直连",
  "不替代专业判断：结论标注「预计/参考」，以主管部门审核为准",
];

export default function DemoModal({ onClose, onStart }: { onClose: () => void; onStart: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [onClose]);

  return (
    <div className="demo-backdrop" role="dialog" aria-modal="true" aria-label="平台演示案例" onClick={onClose}>
      <div className="demo-panel" onClick={(e) => e.stopPropagation()}>
        <header className="demo-head">
          <div>
            <div className="demo-kicker">演示案例 · 非真实企业数据</div>
            <h2>一家制造业小企业，从不知道扣在哪到选对路径</h2>
          </div>
          <button className="demo-close" onClick={onClose} aria-label="关闭演示">
            ✕
          </button>
        </header>

        <div className="demo-steps">
          {DEMO_STEPS.map((step) => (
            <section className="demo-step" key={step.no}>
              <div className="demo-step-no">{step.no}</div>
              <div className="demo-step-body">
                <h3>{step.title}</h3>
                <p className="demo-scene">{step.scene}</p>
                <ul className="demo-actions">
                  {step.actions.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
                <div className="demo-output">{step.output}</div>
              </div>
            </section>
          ))}
        </div>

        <div className="demo-boundary">
          <strong>这个平台的边界</strong>
          <ul>
            {BOUNDARIES.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </div>

        <footer className="demo-foot">
          <span className="demo-disclaimer">演示数字仅用于说明流程，不代表任何真实企业情况。</span>
          <div className="demo-foot-actions">
            <button className="btn-ghost" onClick={onClose}>先随便看看</button>
            <button className="btn" onClick={onStart}>用我自己的数据试一次</button>
          </div>
        </footer>
      </div>
    </div>
  );
}
