import { useEffect, useState } from "react";
import { ArrowDown, ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, Newspaper } from "lucide-react";
import { portalAppHref } from "../PortalPage";
import { desk } from "../../api";
import type { Article } from "../../pages/DeskShared";

function PressStrip(){
  const [index,setIndex]=useState(0);
  const [issue,setIssue]=useState<{day:string;articles:Article[]}>();
  useEffect(()=>{
    let live=true;
    desk<{issue:typeof issue}>("/reader/daily").then(d=>{if(live && d.issue)setIssue(d.issue)}).catch(()=>{});
    return ()=>{live=false};
  },[]);
  const items=issue?.articles.slice(0,5)??[];
  const item=items[index];
  return <aside className="press-strip" aria-label="最新一期日报选读">
    <div className="fp-width">
      <a className="press-name" href="/?page=daily"><Newspaper size={19}/>财税日报</a>
      {issue && <time>{issue.day.replaceAll("-",".")}</time>}
      <a className="press-link" aria-live="polite" href={item?"/?page=daily&day="+issue?.day+"&article="+item.id:"/?page=daily"}>
        <span key={index}>{item?.title||"浏览政策文件、办税问答与案例"}</span><ArrowUpRight size={16}/>
      </a>
      {items.length>1&&<div className="press-step">
        <button aria-label="上一篇" onClick={()=>setIndex((index+items.length-1)%items.length)}><ChevronLeft/></button>
        <span>0{index+1} / 0{items.length}</span>
        <button aria-label="下一篇" onClick={()=>setIndex((index+1)%items.length)}><ChevronRight/></button>
      </div>}
    </div>
  </aside>;
}

export function HeroSection({authenticated,onExplore}:{authenticated:boolean;onExplore:()=>void}){
  return <section className="fp-hero" id="hero">
    <div className="fp-photo" aria-hidden="true">
      <img alt="" src="/desk-daylight.webp" fetchPriority="high" width="1672" height="941"/>
    </div>
    <div className="fp-width fp-copy">
      <div className="fp-eyebrow">企业财税推演平台</div>
      <h1>留抵退税，<br/>何时申请？</h1>
      <p>结合企业的纳税缴费信用和留抵余额，<br/>比较现在申请、修复后申请和继续抵扣的现金流。</p>
      <div className="fp-actions">
        <a className="portal-button" href={portalAppHref(authenticated)}>{authenticated?"回到工作台":"开始测算"}<ArrowRight size={18}/></a>
        <button onClick={onExplore}>查看演示 <ArrowDown size={16}/></button>
      </div>
    </div>
    <PressStrip/>
  </section>
}
