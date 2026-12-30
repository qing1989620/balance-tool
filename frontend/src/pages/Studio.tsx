import {MediaPreview,mediaType} from "./MediaPreview";
import {fileLimit, sizeText, transferFile, type Progress} from "./fileTransfer";
import {useEffect,useRef,useState} from "react";
import {ArrowUp,Check,ChevronDown,CircleDollarSign,Clipboard,Ellipsis,FileText,History,KeyRound,Layers,LogOut,PanelLeft,Paperclip,Pencil,Plus,Search,Server,Settings2,ShieldCheck,SquarePen,Trash2,Users,X,Activity,RotateCw,Download,FolderLock,BookOpen,BriefcaseBusiness,NotebookPen} from "lucide-react";
import {api,studio,studioFile,errText} from "../api";
import {ChatText} from "../ChatText";
import {levels,toolNames,type OpsLevel,type OpsState,type OpsReply} from "./AdminOps";
import "./studio.css";
import {FolderTree, FolderOpen, FolderPlus, Folder, MessagesSquare, ChevronRight, Globe2, ExternalLink} from "lucide-react";
import {ProjectDrawer, Review, type Change} from "./ProjectDrawer";
import "./project.css";

export type Profile={id:string;username:string;display_name:string;owner:boolean;level:OpsLevel;rights:string[];budgets:number[];models:Record<string,{name:string;input:number;output:number;hit:number}>;model:string};
type Account={username:string;active:boolean;level:OpsLevel;rights:string[]};
type Cost={incoming:number;outgoing:number;cached:number;low:number;high:number};
type Bill={all:Cost;month:Cost;balances:{currency:string;total:string;paid:string;grant:string}[];error?:string};
type FileItem={sha256?:string;path?:string;id:string;name:string;size:number;readable:boolean;pdf?:boolean;media?:string};
type Summary={workspace:string;id:string;title:string;touched:number;budget:number};
type Thread=Summary&{personal:boolean;personalUsage:number;personalQuota:number;usage:number;quota:number;uploads:{id:string;received:number;name:string;size:number}[];files:FileItem[];turns:{id:string;question:string;answer:OpsReply&{usage:Cost;prior:number;visual?:string[];parsed?:boolean;cleanupWarning?:boolean;changes?:Change[];project?:string;retry?:boolean;search?:string;searchStatus?:string;sources?:{url:string;title:string}[]};files:string[];at:number;included:boolean}[]};
const label=(n:number)=>n===1e6?"1M":n/1000+"K";
const money=(c:Cost)=>"¥"+c.low.toFixed(5)+" – "+c.high.toFixed(5);
const date=(s:number)=>new Date(s*1000).toLocaleString("zh-CN",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});
const roles=Object.keys(levels) as OpsLevel[];
const rights:Record<string,string>={users:"用户资料与账号管理",usage:"平台用量与问答明细",billing:"DeepSeek 账户余额与费用",upload:"上传和管理工作区文件",publish:"公开发布和下线静态网站",personal:"私人办公区（独立对话和私人文件夹）"};
const blank:Account={username:"",level:"read",active:true,rights:[]};
type Panel="选择工作区"|"联网搜索"|"文档预览"|"模型"|"设置"|"上下文"|"费用"|"管理员"|"文件"|"权限"|"对话选项"|"笔记"|"";
const ideas=["安排本周的学习计划","陪我练习英语对话","帮我整理生活开支"];
const questions=["检查平台健康状况","分析内存占用","对比线上与 GitHub 版本"];
type View="users"|"usage"|"ops"|"chat";
type Props={profile:Profile;view:View;children:React.ReactNode;go:(v:View)=>void;logout:()=>void};
export default function Studio(props:Props){
  const key="studio.mode."+props.profile.id;
  const [personal,setPersonal]=useState(()=>props.profile.rights.includes("personal")&&sessionStorage.getItem(key)==="personal");
  const switchMode=()=>{props.go("chat");sessionStorage.setItem(key,personal?"work":"personal");setPersonal(!personal);};
  return <Workspace {...props} key={personal?"personal":"work"} personal={personal} switchMode={switchMode}/>;
}

function Workspace({profile:p,go,logout,personal,switchMode,view,children}:Props&{personal:boolean;switchMode:()=>void}){
  const [library,setLibrary]=useState<Thread|null>(null);
  const [fileQuery,setFileQuery]=useState("");
  const [noteTitle,setNoteTitle]=useState("");
  const [noteBody,setNoteBody]=useState("");
  const [copyNote,setCopyNote]=useState(false);
  const [side,setSide]=useState(innerWidth>800);
  const [menu,setMenu]=useState<Panel>("");
  const [threads,setThreads]=useState<Summary[]>([]);
  const [thread,setThread]=useState<Thread|null>(null);
  const [status,setStatus]=useState<OpsState|null>(null);
  const [budget,setBudget]=useState(32000);
  const [text,setText]=useState("");
  const [busy,setBusy]=useState(false);
  const [sending,setSending]=useState("");
  const [error,setError]=useState("");
  const [note,setNote]=useState("");
  const [search,setSearch]=useState("");
  const [refs,setRefs]=useState<string[]>([]);
  const webKey="studio.web."+p.id+"."+personal;
  const [web,setWeb]=useState(()=>localStorage.getItem(webKey)||"auto");
  const [dirs,setDirs]=useState<string[]>([]);
  const [dirFilter,setDirFilter]=useState("");
  const [newDir,setNewDir]=useState("");
  const [preview,setPreview]=useState("");
  const [previewFile,setPreviewFile]=useState<FileItem>();
  const [pin,setPin]=useState(false);
  const [skipSuggestion,setSkipSuggestion]=useState(false);
  function clearTools(){setPin(false);setSkipSuggestion(false)}
  const [bill,setBill]=useState<Bill|null>(null);
  const [keyInfo,setKeyInfo]=useState<{mask:string;override:boolean}|null>(null);
  const [secret,setSecret]=useState("");
  const [accounts,setAccounts]=useState<Account[]>([]);
  const [account,setAccount]=useState<Account>(blank);
  const [creating,setCreating]=useState(true);
  const [pwd,setPwd]=useState("");
  const [edit,setEdit]=useState<Summary|null>(null);
  const area=useRef<HTMLTextAreaElement>(null);
  const [progress,setProgress]=useState<Progress|null>(null);
  const abort=useRef<AbortController|null>(null);
  const resume=useRef<string|undefined>(undefined);
  useEffect(()=>()=>abort.current?.abort(),[]);
  const file=useRef<HTMLInputElement>(null);
  const end=useRef<HTMLDivElement>(null);
  const last=(personal?"personal.last.":"ops.last.")+p.id;
  const level=status?.grant.level||"read";
  const can=(right:string)=>p.rights.includes(right);
  const [dirty,setDirty]=useState(false);
  const [drawer,showDrawer]=useState(false);
  const [version,bump]=useState(0);
  const prefs="studio.project."+p.id+"."+(personal?"private":"work")+".";
  const [model,setModel]=useState(()=>localStorage.getItem(prefs+"model")||p.model);
  const [root,setRoot]=useState(()=>localStorage.getItem(prefs+"root")||"");
  const [agent,setAgent]=useState(false);
  const models=p.models||{};
  const activeModel=models[model]?model:p.model;
  const rate=models[activeModel];
  const scope=(path:string,enable:boolean)=>{setRoot(path);localStorage.setItem(prefs+"root",path);setAgent(enable);};
  const selectRoot=(path:string,enable=true)=>{
    if(busy)return;
    if(path!==root){
      if(text.trim()&&!confirm("切换工作区将清空未发送的草稿，继续吗？"))return;
      fresh();
    }
    scope(path,enable); close();mobile();showDrawer(false);go("chat");
  };
  const directories=async()=>{
    if(!canUpload)return [];
    const tree=await studio<{nodes:{path:string;directory:boolean}[]}>("projects?personal="+personal);
    const paths=tree.nodes.filter(t=>t.directory).map(t=>t.path).sort((a,b)=>a.localeCompare(b,"zh-CN",{numeric:true}));
    setDirs(paths);return paths;
  };
  const newWorkspace=()=>void run(async()=>{
    const path=newDir.trim();if(!path||!canUpload||path.includes("/"))return;
    if(text.trim()&&!confirm("切换工作区将清空未发送的草稿，继续吗？"))return;
    await studio("projects",{personal,changes:[{action:"mkdir",path}]});
    await directories();fresh();scope(path,true);
  });
  const refresh=async()=>{
    if(personal)setLibrary(await studio<Thread>("personal",{}));
    else setStatus(await api.opsState());
  };
  const canUpload=personal||can("upload");
  const folder=personal?library:thread;
  const refreshFiles=async()=>{
    const [paths,items]=await Promise.all([directories(),list()]);
    const active=items.find(t=>t.id===thread?.id);
    if(active&&active.workspace!==root){scope(active.workspace,!!active.workspace&&agent);setThread(t=>t?{...t,workspace:active.workspace}:null);}
    else if(root&&!paths.includes(root))scope("",false);
    if(personal)await refresh();else if(thread)await load(thread.id);
  };
  const switchSpace=()=>{if(dirty&&!confirm("切换空间会放弃未保存的文件编辑，继续吗？"))return;if(!text.trim()||confirm("未发送的草稿将清空，确认切换？"))switchMode();};
  const openNote=(title="",body="",copy=false)=>{
    setNoteTitle(title);setNoteBody(body);setCopyNote(copy);panel("笔记");
  };
  const list=async()=>{const items=await studio<Summary[]>(personal?"threads?personal=true":"threads");setThreads(items);return items;};
  const load=async(id:string,restore=false)=>{
    const t=await studio<Thread>("threads/"+id);
    if(t.personal!==personal)throw Error("请在对应空间打开对话");
    setThread(t);setBudget(t.budget);sessionStorage.setItem(last,id);
    if(!restore)return;
    const prev=t.turns.at(-1)?.answer;
    scope(t.workspace||"",!!t.workspace&&canUpload&&(prev?prev.project!=null:true));
    if(prev?.model&&p.models?.[prev.model])setModel(prev.model);
  };
  const run=async(fn:()=>Promise<void>)=>{
    if(busy)return;setBusy(true);setError("");setNote("");
    try{await fn();}catch(e){setError(errText(e));}finally{setBusy(false);setSending("");}
  };
  const close=()=>{setMenu("");setSecret("");setPwd("");setError("");setNote("");};
  const mobile=()=>{if(innerWidth<=800)setSide(false);};
  const panel=(v:Panel)=>{
    close();mobile();setMenu(v);
    if(v==="费用")void run(async()=>setBill(await studio<Bill>("billing")));
    if(v==="文件")setFileQuery("");
    if(v==="选择工作区"){setDirFilter("");setNewDir("");void directories().catch(e=>setError(errText(e)));}
    if(v==="设置"&&p.owner&&!personal)void run(async()=>setKeyInfo(await studio("key")));
    if(v==="管理员")void run(async()=>{setAccounts(await studio("accounts"));setAccount(blank);setCreating(true);});
  };
  const navigate=(v:View)=>{go(v);mobile();showDrawer(false);close();};
  const files=()=>{go("chat");mobile();showDrawer(true);};
  const fresh=()=>{clearTools();navigate("chat");setThread(null);setText("");setRefs([]);setSearch("");sessionStorage.removeItem(last);close();mobile();area.current?.focus();};
  useEffect(()=>{
    void run(async()=>{const [items,paths]=await Promise.all([list(),directories()]);const saved=sessionStorage.getItem(last);
      if(saved&&items.some(t=>t.id===saved))await load(saved,true);
      else scope(paths.includes(root)?root:"",paths.includes(root));await refresh();});
    if(personal)return;
    const timer=setInterval(()=>{if(!document.hidden)void refresh().catch(e=>setError(errText(e)));},12000);
    return ()=>clearInterval(timer);
  },[]);
  useEffect(()=>{end.current?.scrollIntoView({block:"end"});},[thread?.id,thread?.turns.length,sending,view]);
  useEffect(()=>{if(area.current){area.current.style.height="auto";area.current.style.height=area.current.scrollHeight+"px";}},[text]);
  const ensure=async()=>{
    if(thread)return thread.id;
    const t=await studio<Summary>("threads",{budget,personal,workspace:root});await load(t.id);await list();return t.id;
  };
  const send=(value:string)=>{
    const q=value.trim();if(!q)return;
    if(!agent&&!refs.length&&!skipSuggestion&&canUpload&&/上传.{0,12}(文件|材料|资料|文档|附件|课件|pdf)|这[份个张].{0,4}(附件|文档|pdf)/i.test(q)&&up.length){
      panel("文件");setNote("你提到了上传的文件，请勾选要读取的资料，点击完成后再次发送。不勾选则只使用当前对话或目录。");setSkipSuggestion(true);return;
    }
    void run(async()=>{
      setSending(q);
      const id=await ensure();
      const res=await studio<OpsReply>("threads/"+id+"/send",{text:q,files:refs,web,model:activeModel,project:agent&&canUpload?root:null});
      setText("");setSkipSuggestion(false);if(!pin)setRefs([]);await load(id);await list();await refresh();
      if(res.required)setNote("需要"+levels[res.required][0]+"，可在右上角权限菜单中切换。");
    });
  };
  const upload=(files:File[],expected?:string)=>void run(async()=>{
    if(!canUpload)throw Error("当前账号未获上传权限");
    if(files.some(f=>!f.size||f.size>fileLimit))throw Error("请选择非空文件，单个文件最大 500 MB");
    const controller=new AbortController();
    abort.current=controller; setMenu("");
    const id=personal?library?.id:await ensure();
    if(!id)throw Error("文件夹未连接，请刷新后重试");
    try{
      const added:string[]=[];
      for(const f of files){
        const receipt=await transferFile(id,f,controller.signal,setProgress,expected);
        if(/\.(png|jpe?g|webp|gif|pdf|docx?|pptx?|xlsx?)$/i.test(f.name)&&f.size<=32*1024**2)added.push(receipt.id);
      }
      if(added.length)setRefs(current=>Array.from(new Set([...current,...added])).slice(0,5));
      setNote("上传完成。请确认已勾选的引用，发送消息时才会交给模型。");
    }catch(e){
      if(controller.signal.aborted)setNote("已暂停。点击续传并重新选择原文件。");
      else throw e;
    }finally{
      setProgress(null);abort.current=null;setMenu("文件");setFileQuery("");if(personal)await refresh();else await load(id);
    }
  });
  const pickFiles=(id?:string)=>{
    resume.current=id;
    if(file.current){file.current.multiple=!id;file.current.click();}
  };
  const setAccess=(id:OpsLevel)=>void run(async()=>{
    if(id!=="read"&&!confirm("为本次登录开启「"+levels[id][0]+"」15 分钟？切换后原待审批任务失效。"))return;
    await api.opsScope(id);await refresh();close();
  });
  const setKey=(value:string|null)=>void run(async()=>{
    if(!confirm(value?"确认替换所有管理员共用的运维 Key？":"确认恢复平台默认 Key？"))return;
    await studio("key",{secret:value});setSecret("");setKeyInfo(await studio("key"));setNote("已更新运维 Key");setBill(null);
  });
  const previousView=useRef(view);
  useEffect(()=>{
    if(previousView.current!==view&&view==="chat"&&!personal)void refresh().catch(e=>setError(errText(e)));
    previousView.current=view;
  },[view]);
  const accountSave=()=>void run(async()=>{
    if(!creating&&!confirm("保存后，此账号需要重新登录。继续吗？"))return;
    await studio("accounts",{...account,create:creating,password:pwd||undefined});
    setAccounts(await studio("accounts"));setAccount(blank);setCreating(true);setPwd("");setNote("管理员设置已保存");
  });
  const changeBudget=(n:number)=>void run(async()=>{
    if(thread){await studio("threads/"+thread.id,{budget:n},"PATCH");await load(thread.id);}
    setBudget(n);
  });
  const up=folder?.files||[];
  const readable=up.filter(f=>f.readable);
  function retry(q:string,ids:string[]){
    if(text.trim()&&!confirm("用上一条提问替换输入框中的草稿？"))return;
    const available=readable.filter(f=>ids.includes(f.id)).map(f=>f.id);
    const chosen=available.length?available:(readable.length===1?[readable[0].id]:[]);
    setText(q);clearTools();setRefs(chosen);setAgent(false);
    setNote(chosen.length?"已准备原问题和可读附件，请核对文件及检索词后发送。":"已恢复原问题，请先选择附件再发送。");
    if(!chosen.length&&up.length)panel("文件");
    requestAnimationFrame(()=>area.current?.focus());
  }
  const quota=folder&&<div className="st-transfer st-quota">
    {personal&&<><small>私人文件夹　{sizeText(folder.personalUsage)} / {sizeText(folder.personalQuota)}</small>
      <progress value={folder.personalUsage} max={folder.personalQuota}/></>}
    <small>账号总空间（含待续传文件）　{sizeText(folder.usage)} / {sizeText(folder.quota)}</small>
    <progress value={folder.usage} max={folder.quota}/>
  </div>;
  const empty=!thread?.turns.length&&!sending;
  const here=threads.filter(t=>(t.workspace||"")===root);
  const rootLabel=root|| (personal?"私人根目录":"工作根目录");
  const switcher=()=>panel("选择工作区");
  const counts=new Map<string,number>();
  for(const t of threads)counts.set(t.workspace||"",(counts.get(t.workspace||"")||0)+1);
  const folders=["",...dirs].filter(path=>path!==root&&(!path||!path.includes("/"))).slice(0,3);
  const alerts=<>{error&&<div className="st-error" role="alert">{error}</div>}{note&&<div className="st-note" role="status">{note}</div>}</>;
  const composer=<div className="st-compose">
    {canUpload&&<div className="project-context">
      <button disabled={dirty||busy} title="切换工作区" aria-label="切换工作区" onClick={switcher}><FolderOpen size={15}/><span>{rootLabel}</span><ChevronDown size={13}/></button>
      <button title="管理当前工作区文件" onClick={files}><FolderTree size={15}/>文件</button>
      <button disabled={busy} aria-pressed={agent} onClick={()=>setAgent(!agent)}>{agent?"文件 Agent 已开启":"启用文件 Agent"}</button>
    </div>}
    {!menu&&alerts}
    {progress&&<div className="st-transfer" role="status"><div className="st-row">
      <div className="st-spacer"><b>{progress.name}</b><small>{progress.stage} · {sizeText(progress.done)} / {sizeText(progress.total)}</small></div>
      <button onClick={()=>abort.current?.abort()}>暂停</button></div><progress value={progress.done} max={progress.total}/></div>}
    {!!status?.pending.length&&<div className="st-pending">
      {status.pending.map(x=><div key={x.id}><ShieldCheck size={17}/><b>{x.action}</b><span>待审批</span>
        {[false,true].map(ok=><button key={String(ok)} disabled={busy} onClick={()=>void run(async()=>{
          if(ok&&!confirm("确认在生产环境执行「"+x.action+"」？\n"+(status.catalogue.find(t=>t.name===x.action)?.description||"")))return;
          const r=await api.opsDecision(x.id,ok);await refresh();setNote(r.text);
        })}>{ok?"批准执行":"取消"}</button>)}</div>)}
    </div>}
    <div className="st-box">
      {!!refs.length&&<div className="st-cited">{readable.filter(f=>refs.includes(f.id)).map(f=><button key={f.id} disabled={busy} title={"取消引用 "+f.name} onClick={()=>setRefs(refs.filter(id=>id!==f.id))}><FileText size={14}/><span>{f.name}</span><X size={14}/></button>)}
        <label><input type="checkbox" checked={pin} onChange={e=>setPin(e.target.checked)}/>后续每轮引用</label></div>}
      {canUpload&&(up.length>0||!!folder?.uploads.length)&&<button disabled={busy} className="st-chip" onClick={()=>panel("文件")}><FileText size={15}/>{up.length} 个文件 · {folder?.uploads.length?folder.uploads.length+" 个待续传":"引用 "+refs.length}</button>}
      <textarea rows={1} ref={area} value={text} maxLength={24000} placeholder={agent?"在当前工作区提问，或请 AI 阅读和整理文件…":personal?"聊聊学习、生活，或从对话附件引用资料…":"询问服务器状态，或描述你想完成的任务…"} aria-label="发送消息"
        onPaste={e=>{const imgs=Array.from(e.clipboardData.files).filter(f=>f.type.startsWith("image/"));if(canUpload&&!busy&&imgs.length){e.preventDefault();upload(imgs)}}}
        onChange={e=>setText(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.nativeEvent.isComposing&&!e.shiftKey){e.preventDefault();send(text);}}}/>
      <div className="st-row">
        {canUpload&&<><input hidden type="file" multiple ref={file} onChange={e=>{const fs=Array.from(e.target.files||[]);e.target.value="";if(fs.length)upload(fs,resume.current);resume.current=undefined;}}/>
          <button disabled={busy} aria-label="上传文件" title="上传到服务器 · 每个文件最大 500 MB" onClick={()=>pickFiles()}><Paperclip size={19}/></button></>}
        <button disabled={busy} className="st-chip st-web" aria-label="联网搜索" title="自动搜索公开网页并引用来源，可切换联网方式" aria-pressed={web!=="off"} onClick={()=>panel("联网搜索")}><Globe2 size={16}/>{web==="auto"?"自动联网":web==="always"?"始终联网":"不联网"}</button>
        <button className="st-chip" disabled={busy} onClick={()=>panel("上下文")}><Layers size={15}/>{label(budget)} 上下文</button>
        <span className="st-spacer"/>
        <button className="st-send" aria-label="发送" disabled={busy||!text.trim()} onClick={()=>send(text)}>{busy?<RotateCw size={17} className="st-spin"/>:<ArrowUp size={19}/>}</button>
      </div>
    </div>
    {empty&&!agent&&<div className="st-ideas">{(personal?ideas:questions).map(q=><button key={q} disabled={busy} onClick={()=>send(q)}>{q}</button>)}</div>}
    <div className="st-warning">{agent?"目录内按需读取的文件会发送至 DeepSeek。图文由 Flash 阅读，文档解析按页计费。变更仍需确认。":personal?"勾选的附件随消息发送至 DeepSeek。可粘贴截图，图文由 Flash 阅读。":"引用的图文使用 DeepSeek Flash。请勿输入凭据或客户资料。"}</div>
  </div>;
  return <main className={"st"+(personal?" st-personal":"")+(side?" st-open":"")} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(canUpload&&e.dataTransfer.files.length)upload(Array.from(e.dataTransfer.files));}}>
    {side&&<><div className="st-scrim" onClick={()=>setSide(false)}/><aside>
      <div className="st-row st-brand"><img src="/logo.svg?v=ce1" alt=""/>税无遗策<span className="st-spacer"/><button aria-label="收起侧栏" onClick={()=>setSide(false)}><PanelLeft size={18}/></button></div>
      {can("personal")&&<div className="st-modes" aria-label="选择工作空间">
        <button disabled={busy} aria-pressed={!personal} onClick={()=>personal&&switchSpace()}><BriefcaseBusiness size={15}/>工作区</button>
        <button disabled={busy} aria-pressed={personal} onClick={()=>!personal&&switchSpace()}><BookOpen size={15}/>私人办公区</button>
      </div>}
      <button className="st-new" disabled={busy} onClick={fresh}><SquarePen size={17}/>新对话</button>
      <button aria-pressed={view==="chat"&&!drawer} onClick={()=>navigate("chat")}><MessagesSquare size={17}/>AI 对话</button>
      {canUpload&&<button aria-pressed={drawer} onClick={files}><FolderTree size={17}/>资源管理器<span className="st-spacer"/><ChevronRight size={15}/></button>}
      {canUpload&&<div className="st-spaces">
        <div className="st-row"><span>工作区</span><span className="st-spacer"/><button disabled={busy||dirty} onClick={switcher} title="查看全部或新建工作区">全部 <FolderPlus size={15}/></button></div>
        <button disabled={busy||dirty} className="st-space-current" title={rootLabel} onClick={switcher}><FolderOpen size={16}/><span>{rootLabel}</span><small>{here.length}</small><ChevronDown size={13}/></button>
        {folders.map(path=><button key={path} disabled={busy||dirty} onClick={()=>selectRoot(path,!!path)} title={path||"根目录"}><Folder size={15}/><span>{path||(personal?"私人根目录":"工作根目录")}</span><small>{counts.get(path)||0}</small></button>)}
      </div>}
      <label className="st-search"><Search size={16}/><input placeholder="搜索当前工作区的对话" value={search} onChange={e=>setSearch(e.target.value)}/></label>
      {personal?<><button disabled={busy} onClick={()=>panel("文件")}><FolderLock size={17}/>对话附件<span className="st-spacer"/><small>{up.length}</small></button>
        <button disabled={busy} onClick={()=>openNote()}><NotebookPen size={17}/>新建笔记</button>
        {quota}</>:<>
      <button aria-pressed={view==="ops"} onClick={()=>navigate("ops")}><Server size={17}/>运维中心</button>
      {can("users")&&<button aria-pressed={view==="users"} onClick={()=>navigate("users")}><Users size={17}/>用户管理</button>}
      {can("usage")&&<button aria-pressed={view==="usage"} onClick={()=>navigate("usage")}><Activity size={17}/>用量分析</button>}
      {can("billing")&&<button disabled={busy} onClick={()=>panel("费用")}><CircleDollarSign size={17}/>余额与费用</button>}
      </>}
      <div className="st-caption"><History size={14}/>{root?"工作区对话":personal?"私人对话":"对话记录"} · {here.length}</div>
      <div className="st-history">{here.filter(t=>t.title.toLowerCase().includes(search.toLowerCase())).map(t=><div key={t.id} className={t.id===thread?.id?"selected":""}>
        <button title={t.title} disabled={busy} onClick={()=>void run(async()=>{navigate('chat');clearTools();setAgent(false);await load(t.id,true);setText("");setRefs([]);mobile();})}><span>{t.title}</span></button>
        <button aria-label="对话选项" disabled={busy} onClick={()=>{setEdit(t);panel("对话选项");}}><Ellipsis size={16}/></button>
      </div>)}
      {!here.length&&<small>发送第一条消息后，对话将保存在当前工作区。</small>}</div>
      <div className="st-profile"><button disabled={busy} onClick={()=>panel("设置")}><b>{p.username[0].toUpperCase()}</b><span>{p.username}<small>{p.owner?"主管理员":"管理员"}</small></span><Settings2 size={17}/></button><button title="退出登录" aria-label="退出登录" onClick={logout}><LogOut size={17}/></button></div>
    </aside></>}
    {canUpload&&<ProjectDrawer onDirty={setDirty} open={drawer} close={()=>showDrawer(false)} root={root} choose={selectRoot}
      personal={personal} owner={p.owner} publish={can("publish")} attachments={up} version={version}
      refresh={()=>void refreshFiles().catch(e=>setError(errText(e)))} attach={()=>panel("文件")}/>}
    <section className="st-main">
      <header className="st-row">
        {!side&&<button aria-label="打开侧栏" onClick={()=>setSide(true)}><PanelLeft size={19}/></button>}
        {view==="chat"?<button className="st-model" onClick={()=>panel("模型")} disabled={busy}>{rate?.name||activeModel} · {rate?+(rate.input/.1).toFixed(2):1}× <ChevronDown size={15}/></button>:<>
          <strong>{{ops:"运维中心",users:"用户管理",usage:"用量分析"}[view]}</strong>
          <button onClick={()=>navigate("chat")}><MessagesSquare size={15}/>返回对话</button></>}
        <span className="st-spacer"/>
        {personal?<button disabled={busy} className="st-access" onClick={()=>panel("文件")}><FolderLock size={16}/>对话附件</button>:<button disabled={busy} className={"st-access "+level} onClick={()=>panel("权限")}><ShieldCheck size={16}/>{levels[level][0]}<ChevronDown size={14}/></button>}
        <button disabled={busy} aria-label="设置" onClick={()=>panel("设置")}><Settings2 size={19}/></button>
        <button disabled={busy} aria-label="新对话" onClick={fresh}><SquarePen size={18}/></button>
      </header>
      {view!=="chat"?<div key={view} className="studio-admin">{children}</div>:<>
      {empty?<div className="st-empty">{personal?<div className="st-study-mark"><BookOpen size={26}/></div>:<img src="/logo.svg?v=ce1" alt=""/>}<h1>{root?root.split("/").at(-1):personal?"今天想聊点什么？":"今天想处理什么？"}</h1>{composer}</div>:<>
        <div className="st-scroll"><div className="st-feed">
          {thread?.turns.map(r=><article key={r.id}>
            <div className="st-user">{/[$]|\\[\[\(]/.test(r.question)?<ChatText text={r.question}/>:r.question}{up.filter(f=>r.files.includes(f.id)).map(f=><small key={f.id}>↳ {f.name}</small>)}</div>
            <div className="st-assistant"><img src="/logo.svg?v=ce1" alt=""/><div>
              {!r.answer.retry&&!!r.answer.tools?.length&&<small>已检查　{r.answer.tools.map(t=>toolNames[t]||t).join(" · ")}</small>}
              {!!r.answer.visual?.length&&<div className="st-visual-log"><BookOpen size={15}/>图文输入 · Flash　{r.answer.visual.join("、")}{r.answer.parsed?"（解析费另计）":""}</div>}
              {r.answer.cleanupWarning&&<div className="st-error">未确认 DeepSeek 临时文件已清理，请在服务端检查文件列表。</div>}
              <div className="st-answer"><ChatText text={r.answer.text}/></div>
              {r.answer.retry&&<button disabled={busy} className="pr-primary" onClick={()=>retry(r.question,r.files)}><RotateCw size={15}/>重新准备这条提问</button>}
              {r.answer.search&&<details className="st-sources"><summary>联网搜索 · {r.answer.searchStatus==="failed"?"服务暂不可用":(r.answer.sources?.length||0)+" 条结果"}</summary>
                {r.answer.sources?.map((s,i)=><a href={s.url} target="_blank" rel="noreferrer" key={i}>[{i+1}] {s.title} <ExternalLink size={12}/></a>)}</details>}
              {!!r.answer.changes?.length&&r.answer.project===root&&<Review changes={r.answer.changes} root={r.answer.project||""} personal={personal} onDone={()=>{bump(i=>i+1);void refreshFiles().catch(e=>setError(errText(e)))}}/>}
              <div className="st-row st-meta">{personal&&<button disabled={busy} title="保存为私人笔记" onClick={()=>openNote(r.question.slice(0,36),r.answer.text)}><NotebookPen size={15}/>保存笔记</button>}<button title="复制回答" onClick={()=>void run(async()=>{await navigator.clipboard.writeText(r.answer.text);setNote("已复制");})}><Clipboard size={14}/></button>
                <small>{models[r.answer.model||""]?.name}　{date(r.at)}　{r.answer.usage.incoming+r.answer.usage.outgoing} tokens　{money(r.answer.usage)}　{r.included?"":"已排除上下文"}</small></div>
            </div></div>
          </article>)}
          {sending&&<><div className="st-user">{sending}</div><div className="st-row"><RotateCw className="st-spin" size={15}/>{web==="always"?"正在联网查证…":web==="auto"?"正在分析，按需检索网页…":"正在分析…"}</div></>}
          <div ref={end}/>
        </div></div>{composer}</>}
      </>}
    </section>
    {menu&&<div className="st-backdrop" onClick={e=>{if(e.target===e.currentTarget&&!busy)close();}}>
      <section role="dialog" aria-modal="true" aria-label={menu} className="st-modal">
        <div className="st-row"><h2>{menu==="上下文"?"上下文管理器":personal&&menu==="文件"?"对话附件":menu}</h2><span className="st-spacer"/>{busy&&<RotateCw className="st-spin" size={16}/>}<button aria-label="关闭" disabled={busy} onClick={close}><X size={20}/></button></div>
        {alerts}
        <fieldset disabled={busy}>
        {menu==="联网搜索"&&<>
          {([["auto","自动联网","按问题判断是否需要查证，自动搜索并附上来源。"],["always","始终联网","每次提问都查找公开资料，适合新闻、教材与政策研究。"],["off","关闭联网","不检索网页，仅根据当前对话、所选文件及可用工具回答。"]]).map(([id,title,desc])=>
            <button key={id} className="st-choice" aria-pressed={id===web} onClick={()=>{setWeb(id);localStorage.setItem(webKey,id);close()}}><span><b>{title}</b><small>{desc}</small></span>{id===web&&<Check size={17}/>}</button>)}
          <p>AI 从提问提炼公开主题，检索服务不会收到附件或目录内容。每次成功检索约 ¥0.005，另计模型用量。联网当轮不执行服务器变更。</p>
        </>}
        {menu==="选择工作区"&&<>
          <p>每个文件夹单独保存对话。选择子目录后，文件助手只读取该目录及其下级文件。</p>
          <div className="st-row st-new-space"><input aria-label="新工作区名称" placeholder="在根目录新建文件夹" value={newDir} maxLength={160} onChange={e=>setNewDir(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.nativeEvent.isComposing)newWorkspace()}}/>
            <button className="st-primary" disabled={!newDir.trim()||newDir.includes("/")} onClick={newWorkspace}><FolderPlus size={16}/>新建</button></div>
          {dirs.length>5&&<input placeholder="查找文件夹" value={dirFilter} onChange={e=>setDirFilter(e.target.value)}/>}
          <div className="st-space-picker">{["",...dirs].filter(path=>!path||path.toLowerCase().includes(dirFilter.toLowerCase())).map(path=>
            <button className="st-choice" key={path} onClick={()=>selectRoot(path,!!path)} aria-pressed={path===root}>
              {path===root?<FolderOpen size={18}/>:<Folder size={18}/>}<span>{path||(personal?"私人根目录":"工作根目录")}<small>{counts.get(path)||0} 个对话</small></span>{path===root&&<Check size={16}/>}
            </button>)}</div>
        </>}
        {menu==="模型"&&<>
          <p>每 10 万 token 的参考费用（元）。倍率按同一时段 Flash 未命中缓存的输入费用计算。</p>
          {Object.entries(models).map(([id,m])=><button className="st-choice" key={id} aria-pressed={activeModel===id} onClick={()=>{
            setModel(id);localStorage.setItem(prefs+"model",id);close();
          }}><span><b>DeepSeek {m.name}　{+(m.input/.1).toFixed(2)}×</b>
            <small>输入 ¥{m.input}　缓存命中 ¥{m.hit}　输出 ¥{m.output}</small>
            <small>高峰输入 ¥{m.input*2}　缓存命中 ¥{m.hit*2}　输出 ¥{m.output*2}</small>
          </span>{activeModel===id&&<Check size={18}/>}</button>)}
          <p>模型从下一条消息起生效。两款模型均支持 1M 上下文。上方第一行为闲时价格，实际扣费以供应商账单为准。</p>
          <a href="https://api-docs.deepseek.com/zh-cn/quick_start/pricing/" target="_blank" rel="noreferrer">DeepSeek 官方价格 ↗</a>
        </>}
        {menu==="设置"&&<>
          <a href="/?view=portal">返回前台 ↗</a>
          <button onClick={()=>panel("模型")}>切换模型 · {rate?.name}</button>
          <div className="st-label">{p.username} · {p.owner?"主管理员":"管理员"}</div>
          {personal?<button onClick={()=>panel("文件")}><FolderLock size={17}/>对话附件</button>:<button onClick={()=>panel("权限")}><ShieldCheck size={17}/>权限上限 · {levels[p.level][0]}</button>}
          <button onClick={()=>panel("上下文")}><Layers size={17}/>上下文管理器</button>
          {can("billing")&&<button onClick={()=>panel("费用")}><CircleDollarSign size={17}/>DeepSeek 余额与费用</button>}
          {p.owner&&!personal&&<>
            <button onClick={()=>panel("管理员")}><Users size={17}/>管理员账号与授权</button>
            <h3><KeyRound size={16}/> DeepSeek API Key</h3>
            <p>{keyInfo?.override?"运维专用":"平台默认"}　{keyInfo?.mask}。仅影响管理员 AI 对话，验证通过后生效。</p>
            <input autoComplete="new-password" type="password" value={secret} onChange={e=>setSecret(e.target.value)} placeholder="输入新的运维 Key"/>
            <div className="st-row"><button className="st-primary" disabled={!secret.trim()} onClick={()=>setKey(secret.trim())}>验证并保存</button>{keyInfo?.override&&<button onClick={()=>setKey(null)}>恢复默认</button>}</div>
          </>}
          <button onClick={logout}><LogOut size={16}/>退出登录</button>
        </>}
        {menu==="权限"&&<>
          <p>上限为{levels[p.level][0]}。切换后原待审批项失效，变更仍需点选确认，无需重复输入密码。定时更新独立运行。</p>
          {roles.map((id,i)=><button className="st-choice" key={id} disabled={i>roles.indexOf(p.level)||level===id} onClick={()=>setAccess(id)}>
            <span><b>{levels[id][0]}</b><small>{levels[id][1]}</small></span>{level===id&&<Check size={18}/>}</button>)}
          {!!status?.grant.until&&<p>授权至 {date(status.grant.until/1000)}，到期恢复只读。</p>}
        </>}
        {menu==="管理员"&&<>
          <p>私人办公区默认关闭。勾选后，子账号拥有自己的私人对话和文件夹，与该账号的工作文件共用 2 GB。撤销权限会保留数据，重新授权后可继续使用。</p>
          {accounts.map(a=><button key={a.username} className="st-choice" onClick={()=>{setAccount(a);setCreating(false);setPwd("");setNote("");}}>
            <span>{a.username} · {levels[a.level][0]}{!a.active&&" · 已停用"}</span><Pencil size={15}/></button>)}
          <button onClick={()=>{setAccount(blank);setCreating(true);setPwd("");}}><Plus size={16}/>创建管理员</button>
          <h3>{creating?"新账号":"编辑 "+account.username}</h3>
          <input autoComplete="off" aria-label="管理员账号" placeholder="3–32 位字母、数字、下划线或短横线" disabled={!creating} value={account.username} onChange={e=>setAccount({...account,username:e.target.value})}/>
          <input type="password" autoComplete="new-password" placeholder={creating?"设置独立密码，至少 12 位":"重置密码，留空则不修改"} value={pwd} onChange={e=>setPwd(e.target.value)}/>
          <label>运维权限上限<select value={account.level} onChange={e=>setAccount({...account,level:e.target.value as OpsLevel})}>{roles.map(id=><option key={id} value={id}>{levels[id][0]}</option>)}</select></label>
          {Object.entries(rights).map(([id,name])=><label key={id}><input type="checkbox" checked={account.rights.includes(id)} onChange={e=>setAccount({...account,rights:e.target.checked?[...account.rights,id]:account.rights.filter(t=>t!==id)})}/>{name}</label>)}
          <label><input type="checkbox" checked={account.active} onChange={e=>setAccount({...account,active:e.target.checked})}/>启用此账号</label>
          <button className="st-primary" disabled={!account.username||(creating&&pwd.length<12)} onClick={accountSave}>{creating?"创建账号":"保存并撤销旧会话"}</button>
        </>}
        {menu==="上下文"&&<>
          <p>选择当前对话的输入窗口。优先保留最近的完整问答，预留系统提示和回复空间。窗口按文本估算，实际用量以模型返回为准。</p>
          <div className="st-budgets">{p.budgets.map(n=><button key={n} aria-pressed={budget===n} onClick={()=>changeBudget(n)}>{label(n)}</button>)}</div>
          <h3>参与后续对话的记录</h3>
          <p>取消勾选会从上下文排除该轮，历史记录仍会保留。原始附件仅在勾选引用的轮次发送。</p>
          {thread?.turns.slice().reverse().map(t=><label key={t.id}><input type="checkbox" checked={t.included} onChange={()=>void run(async()=>{await studio("threads/"+thread.id+"/toggle/"+t.id,{});await load(thread.id);})}/>{t.question.slice(0,58)}</label>)}
        </>}
        {menu==="费用"&&<>
          <button onClick={()=>panel("费用")}><RotateCw size={15}/>刷新账户余额</button>
          {bill?.error&&<p>{bill.error}</p>}
          {bill?.balances.map(b=><div className="st-total" key={b.currency}><small>DeepSeek 实时可用余额 · {b.currency}</small><strong>{b.total}</strong><small>充值余额 {b.paid}　赠金 {b.grant}</small></div>)}
          {bill&&[bill.month,bill.all].map((c,i)=><div className="st-total" key={i}><b>{i?"工作台累计":"近 30 天"} · 估算区间</b><strong>{money(c)}</strong>
            <small>输入 {c.incoming}　缓存命中 {c.cached}　输出 {c.outgoing} tokens</small></div>)}
          <p>余额覆盖当前 Key 对应账户。用量仅统计本功能上线后的管理员 AI 请求，包含工具调用与历史 Key，按空闲及高峰单价给出范围。</p>
          <a href="https://api-docs.deepseek.com/zh-cn/quick_start/pricing/" target="_blank" rel="noreferrer">查看官方计费规则 ↗</a>
        </>}
        {menu==="笔记"&&personal&&<>
          <input aria-label="笔记标题" placeholder="笔记标题" maxLength={120} value={noteTitle} onChange={e=>setNoteTitle(e.target.value)}/>
          <textarea className="st-notebook" placeholder="写下想法、计划或学习要点…" rows={11} value={noteBody} onChange={e=>setNoteBody(e.target.value)}/>
          <small>{copyNote?"编辑后另存为新文件，保留原件。":"笔记保存为 Markdown 文件。"}只有勾选引用后才会随消息发给模型。</small>
          <button className="st-primary" disabled={!noteBody.trim()} onClick={()=>{
            const name=(noteTitle.trim()||"未命名笔记").replace(/[\\/:*?"<>|]/g,"_").replace(/\.md$/i,"");
            upload([new File([noteBody],name+"-"+Date.now().toString().slice(-7)+".md",{type:"text/markdown"})]);
          }}>{copyNote?"另存副本":"保存到对话附件"}</button>
        </>}
        {menu==="文档预览"&&<><button onClick={()=>panel("文件")}>返回附件</button><b>{previewFile?.name}</b>{previewFile&&mediaType(previewFile.name)&&!preview?<MediaPreview path={"files/"+previewFile.id} name={previewFile.name}/>:<pre className="st-preview">{preview}</pre>}</>}
        {menu==="文件"&&<>
          <p>可勾选 5 份资料，支持截图、图片、扫描版 PDF、Word、PPT、Excel 和文本。单文件可存 500 MB。AI 读取上限为图片 64 MB、PDF 和 Word / PPT 100 MB、表格 32 MB。</p>
          <small>图文引用使用 DeepSeek Flash。文档解析每千页约 ¥1.50，重复引用可能重新计费，处理后请求删除远端临时文件。仅存储的文件不会自动发送。</small>
          {quota}
          <div className="st-row"><button onClick={()=>pickFiles()}><Paperclip size={16}/>继续添加文件</button>
          {personal&&<button onClick={()=>openNote()}><NotebookPen size={16}/>新建笔记</button>}</div>
          {personal&&<input placeholder="搜索文件和笔记" value={fileQuery} onChange={e=>setFileQuery(e.target.value)}/>}
          {folder?.uploads.map(u=><div className="st-row st-transfer" key={u.id}>
            <div className="st-spacer"><b>{u.name}</b><small>{sizeText(u.received)} / {sizeText(u.size)}</small></div>
            <button onClick={()=>pickFiles(u.id)}>续传</button>
            <button title="取消上传" onClick={()=>void run(async()=>{if(confirm("删除已上传的分片？")){await studio("transfers/"+u.id,undefined,"DELETE");await refreshFiles();}})}><Trash2 size={16}/></button>
          </div>)}
          {up.filter(f=>!personal||f.name.toLowerCase().includes(fileQuery.toLowerCase())).map(f=><div className="st-stored" key={f.id}><div className="st-row" key={f.id}><label className="st-spacer"><input type="checkbox" disabled={!f.readable||(!refs.includes(f.id)&&refs.length>=5)} checked={refs.includes(f.id)}
            onChange={e=>setRefs(e.target.checked?[...refs,f.id]:refs.filter(v=>v!==f.id))}/><span>{f.name}<small>{sizeText(f.size)} · {f.readable?(f.media||"文本")+" · 可引用":"仅存储"}</small></span></label>
            <button title="下载" onClick={()=>void run(async()=>{const res=await studioFile("files/"+f.id);const a=document.createElement("a");a.href=URL.createObjectURL(await res.blob());a.download=f.name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);})}><Download size={16}/></button>
            <button title="删除" onClick={()=>void run(async()=>{if(confirm("删除服务器上的 "+f.name+"？")){await studio("files/"+f.id,undefined,"DELETE");setRefs(refs.filter(v=>v!==f.id));await refreshFiles();}})}><Trash2 size={16}/></button></div>
            <div className="st-row">{f.readable&&mediaType(f.name)&&<button onClick={()=>{setPreview("");setPreviewFile(f);setMenu("文档预览")}}><BookOpen size={14}/>查看{f.pdf?" PDF":"原图"}</button>}
            {f.readable&&f.media&&f.media!=="图片"&&<button onClick={()=>void run(async()=>{const data=await studio<{text:string}>("files/"+f.id+"/preview");setPreviewFile(f);setPreview(data.text);setMenu("文档预览");})}><BookOpen size={14}/>预览文字</button>}
            {personal&&f.readable&&!f.media&&<button onClick={()=>void run(async()=>{const r=await studioFile("files/"+f.id);openNote(f.name,await r.text(),true);})}><BookOpen size={14}/>打开文本</button>}{f.path&&<button title={f.path} onClick={()=>void run(async()=>{await navigator.clipboard.writeText(f.path!);setNote("已复制服务器路径");})}><Clipboard size={14}/>复制服务器路径</button>}
            {f.sha256&&<button title={f.sha256} onClick={()=>void run(async()=>{await navigator.clipboard.writeText(f.sha256!);setNote("已复制 SHA-256");})}><Clipboard size={14}/>SHA-256</button>}</div>
          </div>)}
          <button className="st-primary" onClick={close}>完成</button>
        </>}
        {menu==="对话选项"&&edit&&<>
          <input value={edit.title} maxLength={100} onChange={e=>setEdit({...edit,title:e.target.value})}/>
          {canUpload&&<label>所属工作区<select aria-label="所属工作区" value={edit.workspace||""} onChange={e=>setEdit({...edit,workspace:e.target.value})}>
            <option value="">根目录</option>{dirs.map(path=><option key={path} value={path}>{path}</option>)}</select></label>}
          <div className="st-row"><button className="st-primary" disabled={!edit.title.trim()} onClick={()=>void run(async()=>{await studio("threads/"+edit.id,{title:edit.title,workspace:edit.workspace},"PATCH");await list();if(edit.id===thread?.id&&edit.workspace!==root){clearTools();setRefs([]);await load(edit.id,true);setAgent(!!edit.workspace)}close();})}>保存更改</button>
          <button onClick={()=>void run(async()=>{if(confirm(personal?"删除此次私人对话？私人文件夹内的资料会保留。":"删除此对话及其服务器附件？此操作不可恢复。")){await studio("threads/"+edit.id,undefined,"DELETE");if(edit.id===thread?.id)fresh();await list();close();}})}><Trash2 size={15}/>删除对话</button></div>
        </>}
        </fieldset>
      </section>
    </div>}
  </main>;
}
