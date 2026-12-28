import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { desk } from "../api";
import type { Article } from "../pages/DeskShared";
import "./news-index.css";

type Front = { day:string; articles:Article[]; study:{title:string} };

export default function NewsIndex({mode}:{mode:"home"|"personal"|"discussion"}){
  const [edition,setEdition]=useState<Front>();
  useEffect(()=>{
    let live=true;
    desk<{issue:Front|null}>("/reader/daily").then(d=>{
      if(live && d.issue?.articles.length)setEdition(d.issue);
    }).catch(()=>{});
    return ()=>{live=false};
  },[]);
  if(!edition)return null;
  const selection = edition.articles.slice(0,3);
  if(mode==="personal")return <a className="newsline" href="/?page=daily">
    <b>本期选读</b><time>{edition.day.slice(5).replace("-","月")}日</time><span>{edition.study.title}</span><ArrowUpRight size={18}/>
  </a>;
  return <section className={"newsindex ni-"+mode} aria-label={mode==="home"?"日报选读":"讨论素材"}>
    <header><h2>{mode==="home"?"财税日报":"从一篇报道开始"}</h2>
      <a href="/?page=daily">{mode==="home"?edition.day.replaceAll("-","."):"阅读本期"} <ArrowUpRight size={16}/></a>
    </header>
    <div>{selection.map(a=><a key={a.id} href={mode==="home"?"/?page=daily&day="+edition.day:"/?page=forum&source="+a.id}>
      <small>{a.category}　·　{a.publisher}</small>
      <strong>{a.title}</strong><span>{mode==="home"?a.summary:"引用并发起讨论 ↗"}</span>
    </a>)}</div>
  </section>;
}
