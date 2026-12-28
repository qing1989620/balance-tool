import { useState, useRef } from "react";
import { Expand, X } from "lucide-react";

const SHOTS = [
  {
    image: "/screenshots/app-dashboard.png",
    title: "决策总览",
    desc: "信用等级、预计可退税额、三条路径的净现金流，登录后一屏看完。",
  },
  {
    image: "/screenshots/app-credit.png",
    title: "信用体检",
    desc: "本例起评 100 分，扣 35 分，模拟得分为 65 分。查看右侧扣分明细和预计影响。",
  },
  {
    image: "/screenshots/app-refund.png",
    title: "退税测算",
    desc: "查看申请条件的逐项核验结果，区分留抵税额与预计可退金额。",
  },
  {
    image: "/screenshots/app-decision.png",
    title: "联合决策",
    desc: "结合修复成本和预计办理时间，比较不同方案对现金流的影响。",
  },
] as const;

export function ProductSection() {
  const [index, setIndex] = useState(0);
  const detail = useRef<HTMLDialogElement>(null);
  const selected = SHOTS[index];
  return (
    <section className="portal-section portal-product" id="product">
      <header className="portal-section-head">
        <p className="portal-kicker">产品实况</p>
        <h2 className="portal-display">同一份档案，<em>四个视角</em></h2>
        <p className="portal-section-sub">以下截图使用模拟企业数据。切换页面，查看各项测算的输入和结果。</p>
      </header>
      <div className="product-view">
        <div className="product-selector" role="group" aria-label="选择产品页面">
          {SHOTS.map((s,i) => (
            <button type="button" key={s.title} onClick={() => setIndex(i)} aria-pressed={index === i}>
              <small>0{i + 1}</small>{s.title}
            </button>
          ))}
          <p aria-live="polite">{selected.desc}</p>
        </div>
        <button className="product-enlarge" type="button" onClick={() => detail.current?.showModal()} aria-label={"放大" + selected.title}>
          <img key={selected.image} src={selected.image} loading="lazy" width="1192" height="840" alt={selected.title+"演示截图"}/>
          <span><Expand size={16}/>放大</span>
        </button>
      </div>
      <dialog className="product-dialog" ref={detail} aria-label={selected.title} onClick={e => {
        if(e.target === e.currentTarget) detail.current?.close();
      }}>
        <header><strong>{selected.title} · 模拟数据</strong><button type="button" aria-label="关闭预览" onClick={() => detail.current?.close()}><X/></button></header>
        <div data-lenis-prevent=""><img src={selected.image} loading="lazy" alt={selected.title+"演示截图"}/></div>
      </dialog>
    </section>
  );
}
