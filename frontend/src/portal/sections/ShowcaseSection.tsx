import { useState } from "react";
import { ArrowUpRight, Search } from "lucide-react";
import { POLICIES } from "../../data/policies";
import { FEATURED_POLICY_IDS } from "../../data/policyMedia";

const collection = [...new Set([...FEATURED_POLICY_IDS,...POLICIES.map(p=>p.id)])]
  .map(id=>POLICIES.find(p=>p.id===id)).filter((p):p is NonNullable<typeof p>=>!!p);

export function ShowcaseSection(){
  const [q,setQ]=useState("");
  const [all,setAll]=useState(false);
  const [audience,setAudience]=useState("");
  const results=collection.filter(p=>[p.title,p.docNo,p.pain].some(t=>t.replace(/\s/g,"").includes(q.replace(/\s/g,""))));
  const matches=results.filter(p=>!audience||p.audience===audience);
  return <section id="showcase" className="portal-section library">
    <header>
      <h2 className="portal-display">政策文件</h2>
      <label><Search size={17}/><input type="search" value={q} onChange={e=>{setQ(e.target.value);setAll(false)}} aria-label="按标题或文号检索" placeholder="搜索标题或文号"/></label>
    </header>
    <div className="library-tabs" role="group" aria-label="按对象筛选">
      {["","b","c"].map((a,i)=><button key={a} aria-pressed={audience===a} onClick={()=>{setAll(false);setAudience(a)}}>
        {["全部","企业","个人"][i]} <small>{results.filter(p=>!a||p.audience===a).length}</small></button>)}
    </div>
    <div className="library-rows" key={audience}>
      {matches.slice(0,all?undefined:5).map(p=><div key={p.id}>
        <span>{p.audience==="b"?"企业":"个人"}</span>
        <a href={"/?page=policy&id="+encodeURIComponent(p.id)}>{p.title}<small>{p.docNo}</small></a>
        <a href={p.link} target="_blank" rel="noopener noreferrer" aria-label={"查看来源 "+p.title}>来源 <ArrowUpRight size={15}/></a>
      </div>)}
    </div>
    {!matches.length && <p>没有匹配的文件。<button onClick={()=>{setQ("");setAudience("")}}>清除筛选</button></p>}
    {matches.length>5&&<button aria-expanded={all} onClick={()=>{if(all)document.getElementById("showcase")?.scrollIntoView();setAll(!all)}}>{all?"收起文件 ↑":"查看全部 "+matches.length+" 份文件 ↓"}</button>}
  </section>
}
