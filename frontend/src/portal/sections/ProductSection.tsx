import { useState, useRef, useEffect, Fragment, type CSSProperties } from "react";
import { Expand, X, ArrowLeft, ArrowRight } from "lucide-react";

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

const compactQuery = "(max-width: 900px), (max-height: 620px), (prefers-reduced-motion: reduce)";

export function ProductSection() {
  const [index, setIndex] = useState(0);
  const [preview, setPreview] = useState(0);
  const [compact, setCompact] = useState(() => matchMedia(compactQuery).matches);
  const detail = useRef<HTMLDialogElement>(null);
  const marks = useRef<(HTMLDivElement | null)[]>([]);
  const touch = useRef<[number,number] | null>(null);
  const shot = SHOTS[preview];

  useEffect(() => {
    const query = matchMedia(compactQuery);
    const change = () => setCompact(query.matches);
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, []);

  // Sticky cards stop moving at the top. Track their original positions instead.
  useEffect(() => {
    if (compact) return;
    let frame = 0;
    function update() {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        let active = 0;
        marks.current.forEach((mark, i) => {
          if (mark && mark.getBoundingClientRect().top <= parseFloat(getComputedStyle(mark).scrollMarginTop) + innerHeight * .16) active = i;
        });
        setIndex(active);
      });
    }
    update();
    document.addEventListener("scroll", update, true);
    window.addEventListener("resize", update);
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("scroll", update, true);
      window.removeEventListener("resize", update);
    };
  }, [compact]);

  function select(i:number) {
    if (compact) setIndex(i);
    else marks.current[i]?.scrollIntoView({behavior:"smooth"});
  }
  function flip(dir:number) {
    detail.current?.querySelector("div")?.scrollTo(0,0);
    setPreview(p => (p + dir + SHOTS.length) % SHOTS.length);
  }

  return <section className="portal-section portal-product" id="product">
    <div className="demo-layout" data-compact={compact}>
      <div className="demo-steps">
        <p className="portal-kicker">平台演示 · 制造企业示例</p>
        <h2 className="portal-display">从信用记录<br/>到退税测算</h2>
        <div role="group" aria-label="选择产品页面">
          {SHOTS.map((s,i) => <button key={s.title} onClick={() => select(i)} aria-pressed={index === i}>
            <small>0{i + 1}</small>{s.title}
          </button>)}
        </div>
        <p key={index} className="demo-note">{SHOTS[index].desc}</p>
      </div>
      <div className="demo-pages" onTouchStart={e=>{
        touch.current = [e.touches[0].clientX,e.touches[0].clientY];
      }} onTouchEnd={e=>{
        if(!compact || !touch.current || e.touches.length) return;
        const dx=e.changedTouches[0].clientX-touch.current[0];
        if(Math.abs(dx)>46 && Math.abs(dx)>Math.abs(e.changedTouches[0].clientY-touch.current[1]))
          select((index+(dx<0?1:-1)+SHOTS.length)%SHOTS.length);
        touch.current=null;
      }}>
        {SHOTS.map((s,i) => (!compact || index===i) && <Fragment key={s.title}>
          <div className="demo-mark" ref={el=>{marks.current[i]=el}} style={{"--lip":i*36+"px"} as CSSProperties}/>
          <button className="demo-card" style={{"--lip":i*36+"px"} as CSSProperties}
            onClick={() => {setPreview(i); detail.current?.showModal()}} aria-label={"放大" + s.title}>
            <span>0{i + 1}　{s.title}<small>模拟数据</small><Expand size={15}/>放大</span>
            <img src={s.image} loading="lazy" width="1192" height="840" alt={s.title+"演示截图"}/>
          </button>
        </Fragment>)}
      </div>
    </div>
    <dialog className="product-dialog" ref={detail} aria-label={shot.title} onClick={e => {
      if(e.target === e.currentTarget) detail.current?.close();
    }} onKeyDown={e=>{
      if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();flip(e.key==="ArrowRight"?1:-1)}
    }}>
      <header><strong>{shot.title} · 模拟数据</strong>
        <button aria-label="上一页" onClick={()=>flip(-1)}><ArrowLeft size={19}/></button>
        <button aria-label="下一页" onClick={()=>flip(1)}><ArrowRight size={19}/></button>
        <button aria-label="关闭预览" onClick={()=>detail.current?.close()}><X/></button>
      </header>
      <div><img key={shot.image} src={shot.image} alt={shot.title+"演示截图"}/></div>
    </dialog>
  </section>;
}
