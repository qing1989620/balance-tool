import { useEffect, useState } from "react";
import { desk,errText } from "../api";
import type { Topic } from "./DeskShared";

export default function ForumReview(){
  const [rows,setRows]=useState<(Topic & {reasons:string[]})[]>([]);
  const [hidden,setHidden]=useState(false);
  const [version,setVersion]=useState(0);
  const [error,setError]=useState("");
  useEffect(()=>{
    let active=true;
    setRows([]);setError("");
    desk<{items:typeof rows}>("/admin/forum?hidden="+hidden).then(d=>{if(active)setRows(d.items)})
      .catch(e=>{if(active)setError(errText(e))});
    return ()=>{active=false};
  },[hidden,version]);
  async function review(id:string,action:string){
    try {await desk("/admin/forum/"+id+"/"+action,{});setVersion(v=>v+1)}
    catch(e){setError(errText(e))}
  }
  return <details className="card admin-section" style={{marginBottom:16,overflowWrap:"anywhere"}}>
    <summary style={{cursor:"pointer"}}>社区审核 · {hidden?"已隐藏":"待处理"} {rows.length}</summary>
    <div className="btn-row">
      <button className="btn btn-ghost" onClick={()=>setHidden(!hidden)}>{hidden?"返回举报列表":"查看已隐藏内容"}</button>
      <button className="btn btn-ghost" onClick={()=>setVersion(v=>v+1)}>刷新</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {rows.map(r=><article key={r.id}>
      <h3>{r.author} · {r.title}</h3><p>{r.body}</p><p>举报原因　{r.reasons.join("、")}</p>
      <div className="btn-row"><button className="btn" onClick={()=>review(r.id,hidden?"restore":"hide")}>{hidden?"恢复显示":"隐藏内容"}</button>
      {!hidden&&<button className="btn btn-ghost" onClick={()=>review(r.id,"retain")}>保留内容，完成处理</button>}</div>
    </article>)}
  </details>;
}
