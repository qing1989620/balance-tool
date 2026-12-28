import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { desk } from "../api";
import { RiverPrint, type Article } from "../pages/DeskShared";
import "./news-index.css";

type Front = { day:string; articles:Article[]; study:{title:string;ai:boolean;situation:string} };

export default function NewsIndex({mode}:{mode:"home"|"personal"|"discussion"}){
  const [edition,setEdition]=useState<Front>();
  useEffect(()=>{
    let live=true;
    desk<{issue:Front|null}>("/reader/daily").then(d=>{
      if(live && d.issue?.articles.length)setEdition(d.issue);
    }).catch(()=>{});
    return ()=>{live=false};
  },[]);
  if(!edition)return mode==="discussion"?<p className="forum-empty">暂时没有讨论，点击「发布主题」写下你的问题。</p>:null;
  const selection = edition.articles.slice(0,3);
  if(mode==="personal")return <a className="newsline" href="/?page=daily">
    <b>本期选读</b><time>{edition.day.slice(5).replace("-","月")}日</time><span>{edition.study.title}</span><ArrowUpRight size={18}/>
  </a>;
  const base="/?page=daily&day="+edition.day;
  const lead=selection[0];
  if(mode==="home")return <section className="front-spread" aria-label="日报选读">
    <header>
      <h2><a href={base}>财税日报</a></h2>
      <time>{edition.day.replaceAll("-",".")}</time>
      <a href={base}>本期 {edition.articles.length} 篇 <ArrowUpRight size={16}/></a>
    </header>
    <div>
      <a className="front-case" href={base+"&article="+(edition.study.ai?"case":lead.id)}>
        <div><small>{edition.study.ai?"案例研读 · 虚构情境":lead.category}　 /　{lead.publisher}</small>
          <h3>{edition.study.ai?edition.study.title:lead.title}</h3>
          <p>{edition.study.ai?edition.study.situation:lead.summary}</p>
        </div>
        <RiverPrint/>
      </a>
      <div className="front-titles">{edition.articles.slice(1,4).map(a=>
        <a key={a.id} href={base+"&article="+a.id}>
          <small>{a.category}　{a.publisher}　{a.published.slice(5).replace("-",".")}</small>
          <strong>{a.title}</strong>
        </a>)}
      </div>
    </div>
  </section>;
  return <section className="newsindex ni-discussion" aria-label="讨论素材">
    <header><h2>从一篇报道开始</h2>
      <a href={base}>阅读本期 <ArrowUpRight size={16}/></a>
    </header>
    <div>{selection.map(a=><a key={a.id} href={"/?page=forum&source="+a.id}>
      <small>{a.category}　·　{a.publisher}　{a.published}</small>
      <strong>{a.title}</strong><span>引用并发起讨论 ↗</span>
    </a>)}</div>
  </section>;
}
