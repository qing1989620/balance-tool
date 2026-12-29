import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, ArrowUpRight, Pause, Play, FileText, MessagesSquare } from "lucide-react";
import { RiverPrint } from "../../pages/DeskShared";

const stories = [
  { tag:"信用体检 · 模拟数据", title:"扣分以后，\n还能恢复多少分？", link:"动手试算", url:"#journey", art:"score" },
  { tag:"联合决策 · 假设修复生效", title:"先补缴再退税，\n能收回多少现金？", link:"查看测算过程", url:"#product", art:"funds" },
  { tag:"财税日报", title:"从一个案例，\n读懂一份文件。", link:"阅读本期", url:"/?page=daily", art:"press" },
  { tag:"政策文件", title:"核对文号，\n回到政策出处。", link:"查找依据", url:"#showcase", art:"files" },
  { tag:"同业社区", title:"遇到申报难题，\n问问同行。", link:"浏览讨论", url:"/?page=forum", art:"talk" },
];

function Illustration({art}:{art:string}){
  if(art==="score")return <div className="story-gauge">
    <svg viewBox="0 0 200 130">
      <path d="M18 102a82 82 0 0 1 164 0" pathLength="100" stroke="#dfeae5" strokeWidth="10" fill="none"/>
      <path d="M18 102a82 82 0 0 1 164 0" pathLength="100" strokeDasharray="65 100" stroke="#106c57" strokeWidth="10" fill="none"/>
      <path d="M32 102a68 68 0 0 1 136 0" strokeDasharray="1 5" stroke="#425c55" strokeWidth="5" fill="none"/>
      <circle cx="137" cy="29" r="6" fill="#c69752" stroke="white" strokeWidth="2"/>
      <text x="100" y="93" fontFamily="Georgia,serif" fontSize="44" fill="#0a493c" textAnchor="middle">65</text>
      <text x="100" y="119" fill="#4e6a63" textAnchor="middle" fontSize="12">起评 100 分　扣 35 分</text>
    </svg>
  </div>;
  if(art==="funds")return <div className="story-slip">
    <span>预计退税<b>740 万</b></span><span>补缴成本<b>− 5 万</b></span>
    <strong>净现金流</strong><div>735 <small>万元</small></div>
  </div>;
  if(art==="press")return <div className="story-print"><RiverPrint/></div>;
  if(art==="files")return <div className="story-files"><FileText strokeWidth={1.2}/><strong>纳税缴费信用管理办法</strong><span/> <span/> <span/></div>;
  return <div className="story-chat"><MessagesSquare strokeWidth={1.1}/><i>如何核对申报记录？</i><i>先确认所属期。</i></div>;
}

const n=stories.length;
export function Spotlights({authenticated}:{authenticated:boolean}){
  const [step,setStep]=useState(0);
  const [paused,setPaused]=useState(()=>matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [visible,setVisible]=useState(false);
  const [narrow,setNarrow]=useState(()=>matchMedia("(max-width: 900px)").matches);
  const [hidden,setHidden]=useState(document.hidden);
  const [hover,setHover]=useState(false);
  const [focus,setFocus]=useState(false);
  const [drag,setDrag]=useState(0);
  const origin=useRef<{x:number;y:number}|null>(null);
  const suppress=useRef(false);
  const frame=useRef<HTMLElement>(null);
  const selected=(step%n+n)%n;
  const stop=hidden||paused||hover||focus||!visible||drag!==0;
  useEffect(()=>{
    const observer=new IntersectionObserver(([e])=>setVisible(e.intersectionRatio >= .28),{threshold:.28});
    observer.observe(frame.current!);
    const query=matchMedia("(max-width: 900px)");
    const motion=matchMedia("(prefers-reduced-motion: reduce)");
    const update=()=>setNarrow(query.matches);
    const onMotion=()=>{if(motion.matches)setPaused(true)};
    motion.addEventListener("change",onMotion);
    const reset=()=>setHidden(document.hidden);
    query.addEventListener("change",update);
    document.addEventListener("visibilitychange",reset);
    return ()=>{observer.disconnect();motion.removeEventListener('change',onMotion);query.removeEventListener("change",update);document.removeEventListener("visibilitychange",reset)};
  },[]);
  useEffect(()=>{
    if(stop)return;
    const timer=setTimeout(()=>{if(!document.hidden)setStep(s=>s+1)},6000);
    return ()=>clearTimeout(timer);
  },[step,stop]);
  function move(dir:number){setStep(s=>s+dir)}
  return <section ref={frame} aria-label="推荐功能" aria-roledescription="轮播" className="spotlights"
    onPointerEnter={e=>setHover(e.pointerType==="mouse")} onPointerLeave={()=>setHover(false)}
    onFocus={e=>setFocus(e.target.matches(":focus-visible"))} onBlur={()=>setFocus(false)}
    onKeyDown={e=>{if(e.key==="ArrowRight"||e.key==="ArrowLeft"){e.preventDefault();if(e.target instanceof HTMLAnchorElement)frame.current?.querySelector<HTMLButtonElement>(".story-controls button")?.focus();move(e.key==="ArrowRight"?1:-1)}}}>
    <div className="story-window" onPointerDown={e=>{
      if(!e.isPrimary||e.button!==0)return;
      origin.current={x:e.clientX,y:e.clientY};suppress.current=false;
    }} onPointerMove={e=>{
      if(!origin.current||!e.isPrimary)return;
      const dx=e.clientX-origin.current.x;
      if(Math.abs(dx)>8&&Math.abs(dx)>Math.abs(e.clientY-origin.current.y)){
        suppress.current=true;e.currentTarget.setPointerCapture(e.pointerId);setDrag(Math.max(-130,Math.min(130,dx)));
      }
    }} onPointerUp={e=>{
      if(origin.current && suppress.current && Math.abs(e.clientX-origin.current.x)>42)move(e.clientX<origin.current.x?1:-1);
      origin.current=null;setDrag(0);
    }} onPointerCancel={()=>{origin.current=null;setDrag(0)}}
    onPointerLeave={()=>{if(!suppress.current)origin.current=null}}
    onClickCapture={e=>{if(suppress.current&&e.detail>0)e.preventDefault();suppress.current=false}}>
      <div className="fp-width story-deck">
        {[-2,-1,0,1,2,3].map(slot=>{
          const a=stories[(selected+slot+n)%n];
          return <a draggable={false} key={step+slot} href={a.url} className={"story-card story-"+a.art}
            onClick={e=>{
              if(e.defaultPrevented)return;
              if(slot<0||slot>(narrow?0:1)){e.preventDefault();move(slot<0?-1:1)}
            }}
            onMouseDown={e=>{if(slot<0||slot>(narrow?0:1))e.preventDefault()}}
            data-slot={slot} tabIndex={slot===0||(!narrow&&slot===1)?0:-1} aria-hidden={slot<0||slot>(narrow?0:1)}
            style={{transform:`translateX(calc(${slot*100}% + ${slot*18+drag}px))`,transition:drag?"none":undefined}}>
            <small>{a.tag}</small><h2>{a.title}</h2><span>{a.art==="talk"&&!authenticated?"登录后浏览讨论":a.link}<ArrowUpRight size={16}/></span>
            <div className="story-art" aria-hidden="true"><Illustration art={a.art}/></div>
          </a>
        })}
      </div>
    </div>
    <div className="story-controls">
      <button aria-label="上一张卡片" onClick={()=>move(-1)}><ArrowLeft/></button>
      <div>{stories.map((a,i)=><button key={a.art} aria-label={"切换到"+a.tag.split(" ·")[0]} aria-pressed={selected===i}
        onClick={()=>move(((i-selected+n+2)%n)-2)}/>)}</div>
      <button aria-label="下一张卡片" onClick={()=>move(1)}><ArrowRight/></button>
      <button aria-label={paused?"播放轮播":"暂停轮播"} onClick={()=>{setPaused(!paused);if(paused)setFocus(false)}}>{paused?<Play/>:<Pause/>}</button>
    </div>
  </section>
}
