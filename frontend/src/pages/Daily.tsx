import { useEffect, useState } from "react";
import { ArrowLeft, ArrowRight, Search, Library, Newspaper } from "lucide-react";
import { desk, errText } from "../api";
import { localDate, Original, ReadingTools, RiverPrint, type Article } from "./DeskShared";
import "./desk.css";

type Edition = {
  today:string; dates:string[]; total:number; channels_total:number;
  issue:null | {day:string; created:string; channels:number; added:number; articles:Article[];
    study:{title:string; situation:string; analysis:string; takeaway:string; ai:boolean}};
};
function Byline({item}:{item:Article}){
  return <div className="byline"><strong>{item.category}</strong>{item.publisher}<time>{item.published}</time></div>;
}
function Archive() {
  const [input,setInput] = useState("");
  const [q,setQ] = useState("");
  const [offset,setOffset] = useState(0);
  const [category,setCategory] = useState("");
  const [data,setData] = useState<{items:Article[];more:boolean}>();
  const [error,setError] = useState("");
  useEffect(()=>{
    let active=true;
    setData(undefined);
    setError("");
    desk<typeof data>("/reader/archive?"+new URLSearchParams({q,category,offset:String(offset)}))
      .then(v=>{if(active)setData(v)}).catch(e=>{if(active)setError(errText(e))});
    return ()=>{active=false};
  },[q,category,offset]);
  return <section>
    <form className="desk-search" onSubmit={e=>{e.preventDefault();setQ(input.trim());setOffset(0)}}>
      <Search size={19}/><input aria-label="资料关键词" placeholder="查标题、发布单位或原文关键词" type="search" maxLength={80} value={input} onChange={e=>setInput(e.target.value)}/>
      <select aria-label="栏目" value={category} onChange={e=>{setCategory(e.target.value);setOffset(0)}}>
        <option value="">全部栏目</option>{["政策文件","政策解读","办税问答","税务新闻","财经动态"].map(c=><option key={c}>{c}</option>)}
      </select><button>检索</button>
    </form>
    {!data ? <p role="status">{error || "正在检索…"}</p> : <>
      {!data.items.length && <p>没有找到匹配的资料。试试“退税”“捐赠”或“医疗”。</p>}
      {data.items.map(a=><article key={a.id} className="archive-row">
        <Byline item={a}/><h3><Original item={a}/></h3><p>{a.summary}</p>
        <ReadingTools item={a}/><small>采集于 {localDate(a.collected)}（北京时间）</small>
      </article>)}
      <div className="desk-pager">
        <button disabled={!offset} onClick={()=>setOffset(offset-12)}>上一页</button>
        第 {offset/12+1} 页
        <button disabled={!data.more} onClick={()=>setOffset(offset+12)}>下一页</button>
      </div>
    </>}
  </section>;
}

function Stories({items,start=0,anchor=""}:{items:Article[];start?:number;anchor?:string}) {
  return <>{items.map((a,i)=><details key={a.id} id={"read-"+a.id} open={a.id===anchor || (!anchor && start===1 && i===0)}>
    <summary>
      <span className="paper-no">{String(start+i+1).padStart(2,"0")}</span>
      <Byline item={a}/><strong>{a.title}</strong>
    </summary>
    <p>{a.summary}</p><ReadingTools item={a}/>
  </details>)}</>
}

function Directory({items,anchor}:{items:Article[];anchor:string}) {
  const [filter,setFilter] = useState("");
  const rest = items.slice(5);
  const list = filter?items.filter(a=>a.category===filter):rest;
  const split=Math.ceil(list.length/2);
  const first=filter?0:5;
  return <section className="paper-list briefs" id="directory">
    <header><h2>分栏选读</h2>
      <div role="group" aria-label="按栏目阅读">
        {["",...new Set(items.map(a=>a.category))].map(name=>
          <button key={name} aria-pressed={filter===name} onClick={()=>setFilter(name)}>
            {name||"续读"} <sup>{name?items.filter(a=>a.category===name).length:rest.length}</sup>
          </button>)}
      </div>
    </header>
    <div className="reader-cols" key={filter}>
      <div><Stories items={list.slice(0,split)} start={first} anchor={anchor}/></div>
      {split<list.length && <div><Stories items={list.slice(split)} start={first+split} anchor={anchor}/></div>}
    </div>
  </section>
}

function week(d:string){
  return new Date(d+"T12:00:00+08:00").toLocaleDateString("zh-CN",{weekday:"short",timeZone:"Asia/Shanghai"});
}

function printDay(at:string){
  const t = new Date(Date.parse(at)+8*3600000);
  return t.toISOString().slice(0,10);
}

export default function Daily({guest=false}:{guest?:boolean}) {
  const [day,setDay] = useState(()=>new URLSearchParams(location.search).get("day")||"");
  const [data,setData] = useState<Edition>();
  const [archive,setArchive] = useState(false);
  const [error,setError] = useState("");
  useEffect(()=>{
    let active=true;
    setError("");
    desk<Edition>("/reader/daily"+(day?"?day="+encodeURIComponent(day):""))
      .then(d=>{if(active)setData(d)}).catch(e=>{if(active)setError(errText(e))});
    return ()=>{active=false};
  },[day]);
  const [large,setLarge] = useState(false);
  function choose(value:string) {
    setArchive(false);
    setDay(value);
    const url=new URL(location.href);
    url.searchParams.set("page","daily");
    url.searchParams.set("day",value);
    url.searchParams.delete("article");
    url.hash="";
    history.replaceState(history.state,"",url);
  }
  const issue=day && day!==data?.issue?.day ? undefined : data?.issue;
  const anchor=new URLSearchParams(location.search).get("article")||"";
  useEffect(()=>{
    if(!issue || archive || !anchor)return;
    const event=requestAnimationFrame(()=>document.getElementById(anchor==="case"?"case":"read-"+anchor)?.scrollIntoView({block:anchor==="case"?"start":"center"}));
    return ()=>cancelAnimationFrame(event);
  },[issue,archive,anchor]);
  const [lead,...others] = issue?.articles ?? [];
  const study=issue?.study;
  const date=(day && /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : "") || issue?.day || data?.today;
  const same=issue?.articles.filter(a=>a.published===issue.day).length??0;
  return <div className={"desk "+(guest?"guest-paper":"")}>
    {guest && <nav className="guest-nav"><a href="/?view=portal"><ArrowLeft size={16}/>税无遗策</a>
      <a href="/?page=forum">同业社区</a><a href="/?page=login">进入平台 <ArrowRight size={16}/></a></nav>}
    <div className={"paper"+(large?" large-print":"")}>
      <header className="masthead">
        <div className="paper-date">{date && <><strong>{date.replaceAll("-",".")}</strong><span>{new Date(date+"T12:00:00+08:00").toLocaleDateString("zh-CN",{weekday:"long",timeZone:"Asia/Shanghai"})}　网络版</span></>}</div>
        <h1>财税日报<span>税无<br/>遗策</span></h1>
        <div className="edition-choice">
          {data?.dates.length ? <select aria-label="选择期次" value={date} onChange={e=>choose(e.target.value)}>
            {data.dates.map((d,i)=><option key={d} value={d}>{i===0?"最新 · ":""}{d}</option>)}
          </select>:null}
        </div>
      </header>
      {!!data?.dates.length && <nav className="date-rail" aria-label="最近八期">
        {data.dates.slice(0,8).map(d=><button key={d} onClick={()=>choose(d)} aria-current={date===d?"date":undefined} aria-label={d}>
          <span>{d===data.today?"今天":week(d)}</span><b>{d.slice(5).replace("-",".")}</b>
        </button>)}
      </nav>}
      <nav className="paper-tabs">
        <button aria-pressed={!archive} onClick={()=>setArchive(false)}><Newspaper/>本期{issue?` ${issue.articles.length} 篇`:""}</button>
        <button aria-pressed={archive} onClick={()=>setArchive(true)}><Library/>资料库 {data?.total??""}</button>
        <button aria-pressed={large} onClick={()=>setLarge(!large)}>{large?"标准字":"大字版"}</button>
        {issue && <small>{localDate(issue.created)} {printDay(issue.created)>issue.day?"补编":"编发"}　·　{issue.channels} 个来源栏目</small>}
      </nav>
      {error && <p role="alert">{error} <a href="/?page=daily">返回最新一期</a></p>}
      {archive ? <Archive/> : !data || issue===undefined ? !error && <p role="status">正在取报…</p> : !issue || !lead || !study ?
        <p>首期正在编排。稍后再来，或先浏览资料库。</p> : <>
        <div className="edition-info">
          <div>{printDay(issue.created)>issue.day&&<strong>往期补编　</strong>}{same>0?"刊日新稿 "+same+" 篇　·　":""}往期选读 {issue.articles.length-same} 篇</div>
          <div><button onClick={()=>document.getElementById("case")?.scrollIntoView()}>读案例 ↓</button>　<button onClick={()=>document.getElementById("directory")?.scrollIntoView()}>分栏选读 ↓</button></div>
        </div>
        <div className="news-columns" key={issue.day}>
          <div>
            <article className="lead-story" id={"read-"+lead.id}>
              <Byline item={lead}/>
              <h2>{lead.title.length<9 && study.ai ? <a className="article-link" href={lead.url} target="_blank" rel="noopener noreferrer">{study.title}</a> : <Original item={lead}/>}</h2>
              <p>{lead.summary}</p>
              <RiverPrint/>
              <ReadingTools item={lead}/>
            </article>
          </div>
          <aside className="briefs"><h3>头版速览</h3>
            <Stories items={others.slice(0,4)} start={1} anchor={anchor}/>
          </aside>
        </div>
        <article className="desk-study" id="case">
          <h3>案例研读 <small>虚构情境 · {study.ai?"DeepSeek 辅助分析":"阅读练习"}</small></h3>
          <div className="case-spread">
            <div><h2>{lead.title.length<9 && study.ai ? "从“"+lead.title+"”看实际办理" : study.title}</h2>
              <p>{study.situation}</p>
              <small>取材于 <Original item={lead}/></small>
            </div>
            <div>{study.analysis.split(/(?=仍需核查[：:]|还需核实[：:]|需要核实[：:])/).map((t,i)=><p key={i}>{t}</p>)}<blockquote>{study.takeaway}</blockquote>
              <small>依据原文节选编写，不能代替主管机关认定。</small>
            </div>
          </div>
        </article>
        <Directory items={issue.articles} anchor={anchor} key={issue.day}/>
        <footer>{issue.day} 刊　·　{localDate(issue.created)} {printDay(issue.created)>issue.day?"补编":"编发"}　·　原文日期见各条目。新闻、地方答复及案例仅供学习。
          <button onClick={()=>document.querySelector(".masthead")?.scrollIntoView()}>回到报头 ↑</button>
        </footer>
      </>}
    </div>
  </div>;
}
