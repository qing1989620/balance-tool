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
  const issue=data?.issue;
  const [lead,...others] = issue?.articles ?? [];
  const study=issue?.study;
  const date=issue?.day || data?.today;
  return <div className={"desk "+(guest?"guest-paper":"")}>
    {guest && <nav className="guest-nav"><a href="/?view=portal"><ArrowLeft size={16}/>税无遗策</a>
      <a href="/?page=forum">同业社区</a><a href="/?page=login">进入平台 <ArrowRight size={16}/></a></nav>}
    <div className="paper">
      <header className="masthead">
        <div className="paper-date">{date && <><strong>{date.replaceAll("-",".")}</strong><span>{new Date(date+"T12:00:00+08:00").toLocaleDateString("zh-CN",{weekday:"long",timeZone:"Asia/Shanghai"})}　网络版</span></>}</div>
        <h1>财税日报<span>税无<br/>遗策</span></h1>
        <div className="edition-choice">
          {data?.dates.length ? <select aria-label="选择期次" value={issue?.day} onChange={e=>{setDay(e.target.value);setArchive(false);history.replaceState(null,"","/?page=daily&day="+e.target.value)}}>
            {data.dates.map((d,i)=><option key={d} value={d}>{i===0?"最新 · ":""}{d}</option>)}
          </select>:null}
        </div>
      </header>
      <nav className="paper-tabs">
        <button aria-pressed={!archive} onClick={()=>setArchive(false)}><Newspaper/>本期要闻</button>
        <button aria-pressed={archive} onClick={()=>setArchive(true)}><Library/>资料库 {data?.total??""}</button>
        {issue && <small>{localDate(issue.created)} 编发 · 采集 {issue.channels}/{data?.channels_total} 栏</small>}
      </nav>
      {error && <p role="alert">{error} <a href="/?page=daily">返回最新一期</a></p>}
      {archive ? <Archive/> : !data ? !error && <p role="status">正在取报…</p> : !issue || !lead || !study ?
        <p>首期正在编排。稍后再来，或先浏览资料库。</p> : <>
        {data.today !== issue.day && <p className="desk-note">正在阅读 {issue.day} 的存档。每篇文章均标注原始发布日期。</p>}
        {issue.added===0 && <p className="desk-note">本期未收录新条目，从往期资料中选读。</p>}
        <div className="news-columns">
          <div>
            <article className="lead-story">
              <Byline item={lead}/>
              <h2>{lead.title.length<9 && study.ai ? <a className="article-link" href={lead.url} target="_blank" rel="noopener noreferrer">{study.title}</a> : <Original item={lead}/>}</h2>
              <p>{lead.summary}</p>
              <RiverPrint/>
              <ReadingTools item={lead}/>
            </article>
            <article className="desk-study">
              <h3>案例研读 <small>虚构情境 · {study.ai?"DeepSeek 辅助分析":"阅读练习"}</small></h3>
              <h2>{lead.title.length<9 && study.ai ? "从“"+lead.title+"”看实际办理" : study.title}</h2>
              <p>{study.situation}</p><p>{study.analysis}</p>
              <blockquote>{study.takeaway}</blockquote>
              <small>依据头条原文节选编写，不能代替主管机关认定。</small>
            </article>
          </div>
          <aside className="briefs"><h3>本期选读</h3>
            {others.map((a,i)=><details key={a.id} open={i===0}>
              <summary><Byline item={a}/><strong>{a.title}</strong></summary>
              <p>{a.summary}</p><ReadingTools item={a}/>
            </details>)}
          </aside>
        </div>
        <footer>本期新增入库 {issue.added} 条　·　采集自财政部及税务机关公开栏目，原文日期见各条目。新闻、地方答复及案例仅供学习。</footer>
      </>}
    </div>
  </div>;
}
