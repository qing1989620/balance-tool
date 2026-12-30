import {Avatar,type Account,type Person} from "../components/Account";
import NewsIndex from "../components/NewsIndex";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Bookmark, CircleCheck, Flag, MessageCircle, PenLine, Search, Heart, Trash2, X } from "lucide-react";
import { desk, errText } from "../api";
import { localDate, Original, type Topic, type Article } from "./DeskShared";
import "./desk.css";
import "./social.css";

type List = {items:Topic[];author:string;more:boolean};
type Thread = {post:Topic;replies:Topic[];more:boolean};
const kinds=["求助","经验","热点","动态"];
const tabs=["最新","求助","经验","热点","待解决","我的发布","收藏","关注"];
const scopes=["all","all","all","all","open","mine","saved","following"];
const tips=["写清业务发生时间、所在地区和卡住的具体步骤。","分享当时的条件、尝试过的做法和实际结果。","附上资料出处，谈谈这条政策对你有什么影响。","分享一个想法、经历或新发现…"];

export default function Forum({me,edit,refresh}:{me?:Account;edit:()=>void;refresh:()=>void}){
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
  const [kind,setKind]=useState(3);
  const [reply,setReply]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [version,setVersion]=useState(0);
  const [action,setAction]=useState<{id:string;report:boolean}>();
  const [reason,setReason]=useState("");
  const composer=useRef<HTMLDialogElement>(null);
  const confirm=useRef<HTMLDialogElement>(null);
  const [modalError,setModalError]=useState("");
  const [member,setMember]=useState(params.get("member")||"");
  const [viewed,setViewed]=useState<Account>();
  const [people,setPeople]=useState<{items:Person[];more:boolean}>();
  const [relation,setRelation]=useState<"followers"|"following"|"search">("search");
  const [who,setWho]=useState("");
  const [peoplePage,setPeoplePage]=useState(0);
  const [peopleError,setPeopleError]=useState("");
  const members=useRef<HTMLDialogElement>(null);
  const person=member===me?.handle?me:viewed?.handle===member?viewed:undefined;
  function visit(handle:string){
    members.current?.close();setPid("");setMember(handle);setTab(0);setOffset(0);
    setQuery("");setInput("");setThread(undefined);setList(undefined);setReply("");setViewed(undefined);
    history.pushState(null,"","/?page=forum"+(handle?"&member="+encodeURIComponent(handle):""));
    window.scrollTo(0,0);
  }
  function directory(mode:typeof relation,whoId:string){
    setWho(whoId);setRelation(mode);setPeoplePage(0);setPeople(undefined);setPeopleError("");
    members.current?.showModal();
  }
  useEffect(()=>{
    if(!members.current?.open)return;
    let live=true;setPeopleError("");
    const filter=new URLSearchParams({scope:relation,handle:relation==="search"?"":who,q:relation==="search"?who:"",offset:String(peoplePage*20)});
    desk<{items:Person[];more:boolean}>("/community/people?"+filter).then(r=>{if(live)setPeople(r)}).catch(e=>{if(live)setPeopleError(errText(e))});
    return ()=>{live=false};
  },[relation,who,peoplePage,version]);
  useEffect(()=>{
    if(!member||member===me?.handle)return;
    let live=true;
    desk<Account>("/community/member/"+encodeURIComponent(member)).then(r=>{if(live)setViewed(r)}).catch(e=>{if(live)setError(errText(e))});
    return ()=>{live=false};
  },[member,me?.handle,version]);
  function author(a:Person,small=false){
    return <button className="social-author" onClick={()=>visit(a.handle)}><Avatar person={a} size={small?36:44}/>
      <span><strong>{a.name}</strong><small>@{a.handle}</small></span></button>
  }
  function follow(a:Person){
    return !a.mine&&<button className="social-follow" disabled={busy} aria-pressed={a.following}
      onClick={()=>void submit(async()=>{
        if(!me?.active&&!a.following&&!window.confirm("将以 @"+me?.handle+" 关注对方，社区用户可以看到你的公开资料。继续吗？"))return;
        const updated=await desk<Account>("/community/member/"+encodeURIComponent(a.handle)+"/follow",{active:!a.following});
        if(a.handle===member)setViewed(updated);
      })}>{a.following?"已关注":"+ 关注"}</button>
  }
  function profile(a:Account,side=false){
    return <section className={"social-profile"+(side?" compact":"")}>
      <div className="social-identity">{author(a)}{a.mine?<button className="social-follow" onClick={edit}>编辑资料</button>:follow(a)}</div>
      {a.bio&&<p>{a.bio}</p>}
      <div className="social-stats">
        <button onClick={()=>visit(a.handle)}><strong>{a.posts}</strong> 动态</button>
        <button disabled={!a.active} onClick={()=>directory("following",a.handle)}><strong>{a.followingCount}</strong> 关注</button>
        <button disabled={!a.active} onClick={()=>directory("followers",a.handle)}><strong>{a.followers}</strong> 粉丝</button>
        <span><strong>{a.likes}</strong> 获赞</span>
      </div>
    </section>
  }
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
    const pop=()=>{setMember(new URLSearchParams(location.search).get("member")||"");composer.current?.close();confirm.current?.close();setPid(new URLSearchParams(location.search).get("thread")||"");setOffset(0);setReply("");setThread(undefined)};
    window.addEventListener("popstate",pop);
    return ()=>window.removeEventListener("popstate",pop);
  },[]);
  useEffect(()=>{
    let alive=true;
    setError("");
    const filter=new URLSearchParams({q:query,scope:scopes[tab],offset:String(offset)});
    if(member&&member!==me?.handle)filter.set("member",member);
    if(member===me?.handle&&member){if(me.active)filter.set("member",member);else filter.set("scope","mine");}
    if(tab>0&&tab<4)filter.set("kind",tabs[tab]);
    const promise=pid ? desk<Thread>("/forum/"+encodeURIComponent(pid)+"?offset="+offset).then(r=>{if(alive)setThread(r)})
      :desk<List>("/forum?"+filter).then(r=>{if(alive)setList(r)});
    promise.catch(e=>{if(alive){setError(errText(e));setThread(undefined);setList(undefined)}});
    return ()=>{alive=false};
  },[pid,tab,query,offset,version,member,me]);
  function open(id:string){
    history.pushState(null,"","/?page=forum"+(member?"&member="+encodeURIComponent(member):"")+(id?"&thread="+id:""));
    setSource(undefined);setPid(id);setThread(undefined);setList(undefined);setReply("");setOffset(0);
    document.body.scrollTop=document.documentElement.scrollTop=0;
  }
  async function submit(work:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");setModalError("");
    try{await work();refresh();setVersion(v=>v+1)}
    catch(e){if(members.current?.open)setPeopleError(errText(e));else if(composer.current?.open||confirm.current?.open)setModalError(errText(e));else setError(errText(e))}
    finally{setBusy(false)}
  }
  function toggle(p:Topic,type:"bookmark"|"helpful"){
    void submit(async()=>{await desk("/forum/"+p.id+"/react",{kind:type,active:!p.reactions.includes(type)})});
  }
  function card(p:Topic,summary=false,child=false){
    const saved=p.reactions.includes("bookmark"),helpful=p.reactions.includes("helpful"),reported=p.reactions.includes("report");
    return <article className="topic" key={p.id}>
      <div className="topic-line">
        {p.profile?author(p.profile,child):<span>{p.mine?"我 · 旧版化名":p.author}</span>}
        <time>{localDate(p.created)}</time>
        {p.profile&&follow(p.profile)}
        {!child && <b>{p.kind}</b>}{p.resolved && <span className="solved">已解决</span>}
      </div>
      {!child&&p.title&&<h2>{summary?<button onClick={()=>open(p.id)}>{p.title}</button>:p.title}</h2>}
      {summary?<button className="social-body" onClick={()=>open(p.id)}><span className="clamped">{p.body}</span></button>:<p>{p.body}</p>}
      {p.source && <blockquote><small>{p.source.publisher}　{p.source.published}</small><br/><Original item={p.source}/></blockquote>}
      <div className="topic-actions">
        {summary&&<button onClick={()=>open(p.id)}><MessageCircle/>{p.replies} 回复</button>}
        <button disabled={busy||p.mine} aria-pressed={helpful} onClick={()=>toggle(p,"helpful")}><Heart fill={helpful?"currentColor":"none"}/>{helpful?"已赞":"点赞"} {p.helpful}</button>
        {!child&&<button disabled={busy} aria-pressed={saved} onClick={()=>toggle(p,"bookmark")}><Bookmark fill={saved?"currentColor":"none"}/>{saved?"已收藏":"收藏"}</button>}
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
    <header className="forum-top"><div><h1>同业社区</h1><p>分享近况，交流办税经验。</p></div>
      <div className="social-top">{me&&<button title="我的主页" aria-label="我的主页" onClick={()=>visit(me.handle)}><Avatar person={me} size={35}/></button>}
        <button className="desk-primary" onClick={()=>{setModalError("");composer.current?.showModal()}}><PenLine/>发布</button></div>
    </header>
    <div className="forum-layout"><div>
      {pid?<button className="back-feed" onClick={()=>open("")}><ArrowLeft/>回到讨论</button>:<>
        {member?<><button className="back-feed" onClick={()=>visit("")}><ArrowLeft/>返回社区</button>{person&&profile(person)}</>:<>
        <nav className="forum-tabs">{[0,7,1,2,3,4,5,6].map(i=><button key={i} aria-pressed={tab===i}
          onClick={()=>{if(tab!==i){setList(undefined);setTab(i);setOffset(0)}}}>{tabs[i]}</button>)}</nav>
        <form className="desk-search" onSubmit={e=>{e.preventDefault();if(input.trim().startsWith("@")){directory("search",input.trim());setVersion(v=>v+1);return}setOffset(0);setQuery(input.trim());setVersion(v=>v+1)}}>
          <Search/><input type="search" aria-label="搜索讨论" maxLength={80} value={input} onChange={e=>setInput(e.target.value)} placeholder="搜索内容或 @用户名"/>{query&&<button type="button" aria-label="清除搜索" onClick={()=>{setQuery("");setInput("");setOffset(0)}}><X/></button>}<button>搜索</button>
        </form>
        {query&&<button className="social-find" onClick={()=>{directory("search",query);setVersion(v=>v+1)}}>查找用户「{query}」 →</button>}
        {me&&!query&&[0,7,5].includes(tab)&&<button className="social-quick" onClick={()=>{setModalError("");composer.current?.showModal()}}><Avatar person={me} size={40}/><span>有什么想分享的？</span><PenLine/></button>}
        </>}
      </>}
      {error && <p role="alert">{error} <button onClick={()=>setVersion(v=>v+1)}>重试</button></p>}
      {pid ? thread?.post.id===pid ? <>
        {card(thread.post)}
        <h3>回复 · {thread.post.replies}</h3>
        {thread.replies.map(r=>card(r,false,true))}
        {pager(thread.more,30)}
        <form className="reply-box" onSubmit={e=>{e.preventDefault();void submit(async()=>{
          await desk("/forum",{body:reply,parent:pid,as_account:true});setReply("");setOffset(Math.floor(thread.post.replies/30)*30);
        })}}>
          <textarea aria-label="回复内容" placeholder="说说你的经验或需要补充核对的条件…" value={reply} maxLength={3000} onChange={e=>setReply(e.target.value)}/>
          <small>以 @{me?.handle} 回复，登录用户可见。</small><button className="desk-primary" disabled={busy||reply.trim().length<2}>发表回复</button>
        </form>
      </> : !error && <p>正在读取讨论…</p> : !list ? !error&&<p>正在加载…</p> : <>
        {list.items.map(p=>card(p,true))}
        {!list.items.length&&!query&&!member&&tab===0?<NewsIndex mode="discussion"/>:!list.items.length&&<div className="forum-empty"><MessageCircle/><h2>{member?"还没有发布动态":query?"没有匹配的讨论":tab===7?"关注的用户还没有新动态":tab===6?"还没有收藏的主题":tab===4?"暂时没有待解决的问题":"这里还没有主题"}</h2>
          <p>{tab===6?"看到有帮助的讨论，点击收藏即可在这里回看。":"可以先去日报选一篇资料，或者直接写下你的问题。"}</p>
          <a href="/?page=daily">读本期财税日报 →</a></div>}
        {pager(list.more,15)}
      </>}
    </div>
    <aside className="forum-side">
      {me&&profile(me,true)}
      <h3>发言前请留意</h3>
      <p>新动态和回复使用账号资料，登录用户可见。旧版化名发言不会关联到个人主页。</p>
      <p>隐去姓名、税号、电话和账户信息。提问时交代地区、期间与办理进度。</p>
      <p>经验不能代替政策依据。发现广告、冒充官方或隐私泄露，请举报。</p>
      <h3>按话题查讨论</h3>
      <div className="forum-keywords">{["留抵退税","信用修复","申报更正","个税汇算","发票"].map(t=>
        <button key={t} onClick={()=>{if(pid||member)visit("");setInput(t);setQuery(t);setOffset(0);setTab(0);document.querySelector(".forum-top")?.scrollIntoView()}}>{t}</button>)}</div>
      <h3>从原文开始</h3><a href="/?page=daily">选读日报并引用原文 →</a>
      <a href="/?page=qa">请政策助手查找依据 →</a>
    </aside></div>
    <dialog ref={composer} className="desk-modal" aria-label="发布主题" onClose={()=>{if(new URLSearchParams(location.search).has("source"))history.replaceState(null,"","/?page=forum")}}>
      <form onSubmit={e=>{e.preventDefault();void submit(async()=>{
        const result=await desk<{id:string}>("/forum",{as_account:true,title:kind===3?"":title,body,kind:kinds[kind],source:source?.id});
        composer.current?.close();setBody("");setTitle("");setSource(undefined);setKind(3);open(result.id);
      })}}>
        <header><h2>发布到社区</h2><button type="button" aria-label="关闭" onClick={()=>composer.current?.close()}><X/></button></header>
        <div className="forum-tabs">{[3,0,1,2].map(i=><button key={i} type="button" aria-pressed={kind===i} onClick={()=>setKind(i)}>{kinds[i]}</button>)}</div>
        {kind!==3&&<label>标题<input required value={title} onChange={e=>setTitle(e.target.value)} maxLength={90} placeholder="一句话说清你想讨论的事"/></label>}
        {source && <blockquote><Original item={source}/> <button type="button" onClick={()=>setSource(undefined)}>取消引用</button></blockquote>}
        <label>正文<textarea required value={body} onChange={e=>setBody(e.target.value)} maxLength={3000} placeholder={tips[kind]}/></label>
        <small>以 {me?.name} @{me?.handle} 发布，登录用户可见。　{body.length} / 3000</small>
        {modalError && <p role="alert">{modalError}</p>}
        <button className="desk-primary" disabled={busy||(kind!==3&&title.trim().length<4)||body.trim().length<2}>确认发布</button>
      </form>
    </dialog>
    <dialog ref={members} className="desk-modal" aria-label="社区用户" onClose={()=>setWho("")}>
      <header><h2>{relation==="followers"?"粉丝":relation==="following"?"关注列表":"用户搜索"}</h2><button aria-label="关闭" onClick={()=>members.current?.close()}><X/></button></header>
      {peopleError&&<p role="alert">{peopleError}</p>}
      {people?.items.map(a=><div className="social-identity" key={a.handle}>{author(a)}{follow(a)}</div>)}
      {people&&!people.items.length&&<p>没有找到用户</p>}
      {(!!peoplePage||people?.more)&&<div className="desk-pager"><button disabled={!peoplePage} onClick={()=>setPeoplePage(peoplePage-1)}>上一页</button><button disabled={!people?.more} onClick={()=>setPeoplePage(peoplePage+1)}>下一页</button></div>}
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
