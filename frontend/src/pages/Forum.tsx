import NewsIndex from "../components/NewsIndex";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Bookmark, CircleCheck, Flag, MessageCircle, PenLine, Search, ThumbsUp, Trash2, X } from "lucide-react";
import { desk, errText } from "../api";
import { localDate, Original, type Topic, type Article } from "./DeskShared";
import "./desk.css";

type List = {items:Topic[];author:string;more:boolean};
type Thread = {post:Topic;replies:Topic[];more:boolean};
const kinds=["求助","经验","热点"];
const tabs=["全部","求助","经验","热点","待解决","我的发布","收藏"];
const scopes=["all","all","all","all","open","mine","saved"];
const tips=["写清业务发生时间、所在地区和卡住的具体步骤。","分享当时的条件、尝试过的做法和实际结果。","附上资料出处，谈谈这条政策对你有什么影响。"];

export default function Forum(){
  const params = new URLSearchParams(location.search);
  const [tab,setTab]=useState(0);
  const [input,setInput]=useState("");
  const [query,setQuery]=useState("");
  const [offset,setOffset]=useState(0);
  const [pid,setPid]=useState(params.get("thread")||"");
  const [list,setList]=useState<List>();
  const [thread,setThread]=useState<Thread>();
  const [source,setSource]=useState<Article>();
  const [title,setTitle]=useState("");
  const [body,setBody]=useState("");
  const [kind,setKind]=useState(0);
  const [reply,setReply]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [version,setVersion]=useState(0);
  const [action,setAction]=useState<{id:string;report:boolean}>();
  const [reason,setReason]=useState("");
  const composer=useRef<HTMLDialogElement>(null);
  const confirm=useRef<HTMLDialogElement>(null);
  const [modalError,setModalError]=useState("");
  const sourceId=params.get("source");
  useEffect(()=>{
    if(!sourceId)return;
    let alive=true;
    desk<Article>("/reader/source/"+encodeURIComponent(sourceId)).then(a=>{
      if(!alive)return;
      setSource(a);setKind(2);setTitle(a.title.slice(0,90));composer.current?.showModal();
    }).catch(e=>{if(alive)setError(errText(e))});
    return ()=>{alive=false};
  },[sourceId]);
  useEffect(()=>{
    const pop=()=>{composer.current?.close();confirm.current?.close();setPid(new URLSearchParams(location.search).get("thread")||"");setOffset(0);setReply("");setThread(undefined)};
    window.addEventListener("popstate",pop);
    return ()=>window.removeEventListener("popstate",pop);
  },[]);
  useEffect(()=>{
    let alive=true;
    setError("");
    const filter=new URLSearchParams({q:query,scope:scopes[tab],offset:String(offset)});
    if(tab>0&&tab<4)filter.set("kind",tabs[tab]);
    const promise=pid ? desk<Thread>("/forum/"+encodeURIComponent(pid)+"?offset="+offset).then(r=>{if(alive)setThread(r)})
      :desk<List>("/forum?"+filter).then(r=>{if(alive)setList(r)});
    promise.catch(e=>{if(alive){setError(errText(e));setThread(undefined);setList(undefined)}});
    return ()=>{alive=false};
  },[pid,tab,query,offset,version]);
  function open(id:string){
    history.pushState(null,"","/?page=forum"+(id?"&thread="+id:""));
    setSource(undefined);setPid(id);setThread(undefined);setList(undefined);setReply("");setOffset(0);
    document.body.scrollTop=document.documentElement.scrollTop=0;
  }
  async function submit(work:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");setModalError("");
    try{await work();setVersion(v=>v+1)}
    catch(e){if(composer.current?.open||confirm.current?.open)setModalError(errText(e));else setError(errText(e))}
    finally{setBusy(false)}
  }
  function toggle(p:Topic,type:"bookmark"|"helpful"){
    void submit(async()=>{await desk("/forum/"+p.id+"/react",{kind:type,active:!p.reactions.includes(type)})});
  }
  function card(p:Topic,summary=false,child=false){
    const saved=p.reactions.includes("bookmark"),helpful=p.reactions.includes("helpful"),reported=p.reactions.includes("report");
    return <article className="topic" key={p.id}>
      <div className="topic-line">
        <span className="avatar-mark" aria-hidden="true">{p.author.slice(-2)}</span>
        {p.mine?"我":p.author} <time>{localDate(p.created)}</time>
        {!child && <b>{p.kind}</b>}{p.resolved && <span className="solved">已解决</span>}
      </div>
      {!child&&<h2>{summary?<button onClick={()=>open(p.id)}>{p.title}</button>:p.title}</h2>}
      <p className={summary?"clamped":""}>{p.body}</p>
      {p.source && <blockquote><small>{p.source.publisher}　{p.source.published}</small><br/><Original item={p.source}/></blockquote>}
      <div className="topic-actions">
        {summary&&<button onClick={()=>open(p.id)}><MessageCircle/>{p.replies} 回复</button>}
        <button disabled={busy||p.mine} aria-pressed={helpful} onClick={()=>toggle(p,"helpful")}><ThumbsUp/>有用 {p.helpful}</button>
        {!child&&<button disabled={busy} aria-pressed={saved} onClick={()=>toggle(p,"bookmark")}><Bookmark/>{saved?"已收藏":"收藏"}</button>}
        {!summary&&!child&&p.mine&&p.kind==="求助"&&<button disabled={busy} onClick={()=>void submit(async()=>{
          await desk("/forum/"+p.id+(p.resolved?"/reopen":"/resolve"),{});
        })}><CircleCheck/>{p.resolved?"重新打开":"标记解决"}</button>}
        <button className="topic-more" disabled={busy||reported} onClick={()=>{
          setAction({id:p.id,report:!p.mine});setReason("");setModalError("");confirm.current?.showModal();
        }}>{p.mine?<Trash2/>:<Flag/>}{p.mine?"删除":reported?"已举报":"举报"}</button>
      </div>
    </article>;
  }
  function pager(more:boolean,step:number){
    return (offset>0 || more) && <div className="desk-pager">
      <button disabled={!offset} onClick={()=>setOffset(offset-step)}>上一页</button>
      第 {offset/step+1} 页<button disabled={!more} onClick={()=>setOffset(offset+step)}>下一页</button>
    </div>;
  }
  return <div className="desk forum">
    <header className="forum-top"><div><h1>同业社区</h1><p>聊办税经验，一起核对政策。</p></div>
      <button className="desk-primary" onClick={()=>{setModalError("");composer.current?.showModal()}}><PenLine/>发布主题</button>
    </header>
    <div className="forum-layout"><div>
      {pid?<button className="back-feed" onClick={()=>open("")}><ArrowLeft/>回到讨论</button>:<>
        <nav className="forum-tabs">{tabs.map((t,i)=><button key={t} aria-pressed={tab===i}
          onClick={()=>{if(tab!==i){setList(undefined);setTab(i);setOffset(0)}}}>{t}</button>)}</nav>
        <form className="desk-search" onSubmit={e=>{e.preventDefault();setOffset(0);setQuery(input.trim());setVersion(v=>v+1)}}>
          <Search/><input type="search" aria-label="搜索讨论" maxLength={80} value={input} onChange={e=>setInput(e.target.value)} placeholder="搜索标题或正文"/>{query&&<button type="button" aria-label="清除搜索" onClick={()=>{setQuery("");setInput("");setOffset(0)}}><X/></button>}<button>搜索</button>
        </form>
      </>}
      {error && <p role="alert">{error} <button onClick={()=>setVersion(v=>v+1)}>重试</button></p>}
      {pid ? thread?.post.id===pid ? <>
        {card(thread.post)}
        <h3>回复 · {thread.post.replies}</h3>
        {thread.replies.map(r=>card(r,false,true))}
        {pager(thread.more,30)}
        <form className="reply-box" onSubmit={e=>{e.preventDefault();void submit(async()=>{
          await desk("/forum",{body:reply,parent:pid});setReply("");setOffset(Math.floor(thread.post.replies/30)*30);
        })}}>
          <textarea aria-label="回复内容" placeholder="说说你的经验或需要补充核对的条件…" value={reply} maxLength={3000} onChange={e=>setReply(e.target.value)}/>
          <button className="desk-primary" disabled={busy||reply.trim().length<2}>发表回复</button>
        </form>
      </> : !error && <p>正在读取讨论…</p> : !list ? !error&&<p>正在加载…</p> : <>
        {list.items.map(p=>card(p,true))}
        {!list.items.length&&!query&&tab===0?<NewsIndex mode="discussion"/>:!list.items.length&&<div className="forum-empty"><MessageCircle/><h2>{query?"没有匹配的讨论":tab===6?"还没有收藏的主题":tab===4?"暂时没有待解决的问题":"这里还没有主题"}</h2>
          <p>{tab===6?"看到有帮助的讨论，点击收藏即可在这里回看。":"可以先去日报选一篇资料，或者直接写下你的问题。"}</p>
          <a href="/?page=daily">读本期财税日报 →</a></div>}
        {pager(list.more,15)}
      </>}
    </div>
    <aside className="forum-side">
      <h3>在这里，你是</h3>
      <div className="pen-name"><span aria-hidden="true">{list?.author.slice(-2)||"同"}</span>{list?.author||"社区读者"}</div>
      <h3>发言前请留意</h3>
      <p>帖子和回复均显示社区化名，登录用户可见。</p>
      <p>隐去姓名、税号、电话和账户信息。提问时交代地区、期间与办理进度。</p>
      <p>经验不能代替政策依据。发现广告、冒充官方或隐私泄露，请举报。</p>
      <h3>按话题查讨论</h3>
      <div className="forum-keywords">{["留抵退税","信用修复","申报更正","个税汇算","发票"].map(t=>
        <button key={t} onClick={()=>{if(pid)open("");setInput(t);setQuery(t);setOffset(0);setTab(0);document.querySelector(".forum-top")?.scrollIntoView()}}>{t}</button>)}</div>
      <h3>从原文开始</h3><a href="/?page=daily">选读日报并引用原文 →</a>
      <a href="/?page=qa">请政策助手查找依据 →</a>
    </aside></div>
    <dialog ref={composer} className="desk-modal" aria-label="发布主题" onClose={()=>{if(new URLSearchParams(location.search).has("source"))history.replaceState(null,"","/?page=forum")}}>
      <form onSubmit={e=>{e.preventDefault();void submit(async()=>{
        const result=await desk<{id:string}>("/forum",{title,body,kind:kinds[kind],source:source?.id});
        composer.current?.close();setBody("");setTitle("");setSource(undefined);setKind(0);open(result.id);
      })}}>
        <header><h2>发布主题</h2><button type="button" aria-label="关闭" onClick={()=>composer.current?.close()}><X/></button></header>
        <div className="forum-tabs">{kinds.map((k,i)=><button key={k} type="button" aria-pressed={kind===i} onClick={()=>setKind(i)}>{k}</button>)}</div>
        <label>标题<input required value={title} onChange={e=>setTitle(e.target.value)} maxLength={90} placeholder="一句话说清你想讨论的事"/></label>
        {source && <blockquote><Original item={source}/> <button type="button" onClick={()=>setSource(undefined)}>取消引用</button></blockquote>}
        <label>正文<textarea required value={body} onChange={e=>setBody(e.target.value)} maxLength={3000} placeholder={tips[kind]}/></label>
        <small>以固定化名向所有登录用户公开，请删除个人及企业敏感信息。　{body.length} / 3000</small>
        {modalError && <p role="alert">{modalError}</p>}
        <button className="desk-primary" disabled={busy||title.trim().length<4||body.trim().length<2}>确认发布</button>
      </form>
    </dialog>
    <dialog ref={confirm} className="desk-modal" aria-label="确认操作">
      <form onSubmit={e=>{e.preventDefault(); if(action)void submit(async()=>{
        await desk("/forum/"+action.id+(action.report?"/react":"/delete"),action.report?{kind:"report",reason}:{});
        confirm.current?.close();if(action.id===pid&&!action.report)open("");
      })}}>
        <header><h2>{action?.report?"举报内容":"确认删除？"}</h2><button type="button" aria-label="取消" onClick={()=>confirm.current?.close()}><X/></button></header>
        {action?.report?<label>举报原因<input required maxLength={100} placeholder="请简述原因，提交给管理员" value={reason} onChange={e=>setReason(e.target.value)}/></label>
          :<p>删除后无法恢复。删除主题会同时移除主题下的全部回复。</p>}
        {modalError && <p role="alert">{modalError}</p>}
        <button className="desk-primary" disabled={busy}>{action?.report?"提交举报":"确认删除"}</button>
      </form>
    </dialog>
  </div>;
}
