import {MediaPreview,mediaType} from "./MediaPreview";
import {useState,useEffect,useRef} from "react";
import {ChevronRight,ChevronDown,Folder,FolderOpen,File,FilePlus2,FolderPlus,RotateCw,Download,Globe2,X,ArrowLeft,Save,Trash2,Pencil,FolderRoot,Check,Upload,Paperclip,ExternalLink} from "lucide-react";
import {studio,studioFile,errText} from "../api";
import {sizeText,fileLimit,partSize,transferFile} from "./fileTransfer";

export type Change={action:"save"|"mkdir"|"remove"|"move"|"import";path:string;revision?:string;text?:string;target?:string;attachment?:string};
type Entry={path:string;revision:string;size:number;directory:boolean};
type Site={slug:string;folder:string;touched:number;size:number};
type Tree={pending?:{id:string;path:string;size:number;received:number}[];nodes:Entry[];sites:Site[];usage:number;quota:number;personalUsage:number;personalQuota:number};
type Doc={path:string;text:string;revision?:string;readonly?:boolean};
type Mount={path:string;label:string;directory:boolean};
type Props={onDirty:(dirty:boolean)=>void;open:boolean;close:()=>void;personal:boolean;owner:boolean;publish:boolean;root:string;choose:(root:string,enable?:boolean)=>void;
  refresh:()=>void;attach:()=>void;version:number;attachments:{id:string;name:string;size:number}[]};
const parent=(s:string)=>s.split("/").slice(0,-1).join("/");
const base=(s:string)=>s.split("/").pop();
const join=(a:string,b:string)=>a?a+"/"+b:b;
const link=(s:string)=>"/api/v1/sites/"+s+"/";

export function Review({changes,root,personal,onDone}:{changes:Change[];root:string;personal:boolean;onDone:()=>void}){
  const [msg,setMsg]=useState("");
  const [done,setDone]=useState(false);
  const [working,setWorking]=useState(false);
  return <details className="pr-review">
    <summary>审阅 {changes.length} 项文件变更 · /{root} {done?" · 已应用":""}</summary>
    {changes.map(c=><div key={c.path}><b>{c.action==="mkdir"?"新目录":c.revision?"替换全文":"新文件"}　{c.path}</b>
      {c.text&&<pre>{c.text}</pre>}</div>)}
    {!done&&<button disabled={working} className="pr-primary" onClick={async()=>{
      if(!confirm("确认在 /"+root+" 应用这些变更？标记为替换的文件将以建议全文保存。"))return;
      setWorking(true);
      try{await studio("projects",{personal,root,changes});setDone(true);setMsg("保存成功");onDone()}
      catch(e){setMsg(errText(e))}finally{setWorking(false)}
    }}><Check size={16}/>应用到目录</button>}<small>{msg}</small>
  </details>
}

export function ProjectDrawer(p:Props){
  const [tree,setTree]=useState<Tree|null>(null);
  const [folder,setFolder]=useState(p.root);
  useEffect(()=>{setFolder(p.root);setOmit([])},[p.root]);
  const [expanded,setExpanded]=useState<string[]>([]);
  useEffect(()=>{if(p.open)setExpanded(old=>Array.from(new Set([...old,...p.root.split("/").map((_,i,a)=>a.slice(0,i+1).join("/"))])))},[p.open,p.root]);
  const [doc,setDoc]=useState<Doc|null>(null);
  const [draft,setDraft]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [mode,setMode]=useState<"tree"|"publish"|"server"|"import">("tree");
  const [mounts,setMounts]=useState<Mount[]>([]);
  const [location,setLocation]=useState("");
  const [more,setMore]=useState(false);
  const [query,setQuery]=useState("");
  const [slug,setSlug]=useState("");
  const [omit,setOmit]=useState<string[]>([]);
  const picker=useRef<HTMLInputElement>(null);
  const folderPicker=useRef<HTMLInputElement>(null);
  const [uploading,setUploading]=useState("");
  const uploadAbort=useRef<AbortController|null>(null);
  const lines=useRef<HTMLDivElement>(null);
  const dirty=!!doc&&doc.text!==draft;
  useEffect(()=>{p.onDirty(dirty);return ()=>p.onDirty(false)},[dirty]);
  const files=tree?.nodes||[];
  const list=files.filter(n=>folder&&!n.directory&&n.path.startsWith(folder+"/")&&
    /\.(html|m?js|css|jpg|jpeg|png|svg|woff2|gif|webp|avif|ico|json|txt)$/i.test(n.path)&&
    !n.path.split("/").some(k=>k.startsWith(".")));
  const previous=tree?.sites.find(s=>s.slug===slug);
  const param="?personal="+p.personal;
  const load=async()=>setTree(await studio<Tree>("projects"+param));
  useEffect(()=>{if(p.open){setError("");void load().catch(e=>setError(errText(e)))}},[p.open,p.version]);
  useEffect(()=>{
    if(!dirty)return;
    const warn=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=""};
    window.addEventListener("beforeunload",warn);
    return ()=>window.removeEventListener("beforeunload",warn);
  },[dirty]);
  async function run(fn:()=>Promise<void>){
    if(busy)return;
    setBusy(true);setError("");setNotice("");
    try{await fn()}catch(e){setError(errText(e))}finally{setBusy(false)}
  }
  function closeDoc(){
    if(dirty&&!confirm("放弃未保存的编辑？"))return false;
    setDoc(null);setDraft("");setError("");return true;
  }
  function showDoc(d:Doc){setDoc(d);setDraft(d.text)}
  function select(dir:string){setFolder(dir);setExpanded(a=>a.includes(dir)?a:[...a,dir]);setOmit([])}
  const read=async(path:string)=>showDoc(mediaType(path)?{path,text:"",readonly:true}:
    await studio<Doc>("projects/file"+param+"&path="+encodeURIComponent(path)));
  async function mutate(c:Change){
    await studio("projects",{root:"",personal:p.personal,changes:[c]});
    await load();p.refresh();
  }
  function save(){
    if(!doc||doc.readonly||!dirty)return;
    void run(async()=>{
      await mutate({action:"save",path:doc.path,text:draft,revision:doc.revision});
      await read(doc.path);setNotice("已保存");
    });
  }
  function create(dir:boolean,attachment?:Props["attachments"][number]){
    if(!closeDoc())return;
    const name=prompt((dir?"新建目录":"文件名")+" · /"+folder,attachment?.name||"")?.trim();
    if(!name)return;
    const path=join(folder,name);
    void run(async()=>{
      await mutate({action:dir?"mkdir":attachment?"import":"save",path,attachment:attachment?.id});
      setMode("tree");select(dir?path:folder);
      if(!dir&&!attachment)await read(path);
      setNotice("已创建 "+name);
    });
  }
  function manage(n:Entry,move:boolean){
    if(!closeDoc())return;
    const target=move?prompt("重命名或移动到（从空间根目录起）",n.path)?.trim():undefined;
    if(move?(!target||target===n.path):!confirm("确认删除 "+n.path+"？"))return;
    void run(async()=>{
      await mutate({action:move?"move":"remove",path:n.path,revision:n.revision,target});
      if(n.directory){
        select(parent(n.path));
      }
      setNotice(move?"已移动":"已删除");
    });
  }
  function direct(input:HTMLInputElement|FileList){
    const picked=Array.from(input instanceof HTMLInputElement?input.files||[]:input);
    if(input instanceof HTMLInputElement)input.value="";
    if(!picked.length||!closeDoc())return;
    void run(async()=>{
      const queue=picked.map(file=>({file,path:join(folder,file.webkitRelativePath||file.name)}));
      if(queue.some(x=>x.file.size>fileLimit))throw Error("单个文件最大 500 MB，请拆分超出限制的文件。");
      if(queue.some(x=>x.path.split("/").some(k=>k.startsWith(".")||k==="node_modules")))throw Error("请移除隐藏文件与依赖目录后重试，建议选择构建产物目录。");
      const existing=queue.filter(x=>files.some(n=>n.path===x.path));
      if(existing.length===queue.length)throw Error("存在同名文件，请先改名或选择空目录。");
      if(existing.length&&!confirm("有 "+existing.length+" 个同名文件，跳过它们并上传剩余文件？"))return;
      if(queue.length>300)throw Error("一次最多上传 300 个文件。");
      if(!existing.length&&!confirm("上传 "+queue.length+" 个文件到 /"+folder+"？不会自动发布。"))return;
      let count=0;
      const controller=new AbortController();
      uploadAbort.current=controller;
      try{
        for(const x of queue){
          if(existing.includes(x))continue;
          setUploading((count+1)+" / "+queue.length+"　"+x.file.name);
          controller.signal.throwIfAborted();
          if(x.file.size>partSize){
            await transferFile({personal:p.personal,path:x.path},x.file,controller.signal,progress=>
              setUploading((count+1)+" / "+queue.length+"　"+progress.name+" · "+progress.stage+" "+
                Math.floor(100*progress.done/progress.total)+"% · "+sizeText(progress.total)));
          }else await studioFile("projects/local"+param+"&path="+encodeURIComponent(x.path),x.file);
          count++;
        }
      }catch(e){
        if(!controller.signal.aborted)throw e;
      }finally{
        uploadAbort.current=null;
        setUploading("");setNotice(controller.signal.aborted?"上传已暂停，重新选择原文件即可续传。":"已上传 "+count+" 个文件");select(folder);await load();p.refresh();
      }
    })
  }
  function getFile(path:string){
    void run(async()=>{
      const res=await studioFile("projects/file"+param+"&download=true&path="+encodeURIComponent(path));
      const a=document.createElement("a");a.href=URL.createObjectURL(await res.blob());a.download=base(path)||"file";a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    });
  }
  function server(path="",search=""){
    if(!closeDoc())return;
    void run(async()=>{
      const data=await studio<{path:string;text?:string;entries:Mount[];more:boolean}>("projects/reference?path="+encodeURIComponent(path)+"&search="+encodeURIComponent(search));
      setMode("server");
      if(data.text!==undefined)showDoc({path:data.path,text:data.text,readonly:true});
      else{setMounts(data.entries);setLocation(path);setMore(!!data.more);setQuery(search)}
    })
  }
  function publish(remove?:Site){
    const name=remove?.slug||slug;
    const assets=list.filter(f=>!omit.includes(f.path));
    if(!confirm(remove?"下线 "+name+"？原文件将保留。":
      "确认将 "+assets.length+" 个文件公开到 arllm.cn"+link(name)+"？请确认不含隐私、密钥或客户资料。"+(previous?"将覆盖已发布版本。":"")))return;
    void run(async()=>{
      const files=Object.fromEntries(assets.map(f=>[f.path.slice(folder.length+1),f.revision]));
      await studio("projects/publish",{personal:p.personal,slug:name,folder,files:remove?{}:files,
        previous:(remove||previous)?.touched,remove:!!remove});
      await load();p.refresh();setNotice(remove?"站点已下线":"已发布，可从站点列表打开");
    });
  }
  const children=new Map<string,Entry[]>();
  for(const n of files){const k=parent(n.path);const arr=children.get(k)||[];arr.push(n);children.set(k,arr)}
  function branch(dir:string,depth=0):React.ReactNode{
    return children.get(dir)?.sort((a,b)=>Number(b.directory)-Number(a.directory)||a.path.localeCompare(b.path,"zh-CN")).map(n=>{
      const on=expanded.includes(n.path);
      return <div key={n.path}>
        <div className={"pr-item"+((n.directory?folder:doc?.path)===n.path?" active":"")} style={{paddingLeft:depth*13}}>
          <button title={n.path} onClick={()=>{
            if(n.directory){setFolder(n.path);setExpanded(on?expanded.filter(x=>x!==n.path):[...expanded,n.path])}
            else if(closeDoc())void run(()=>read(n.path))
          }}>{n.directory?(on?<><ChevronDown/><FolderOpen/></>:<><ChevronRight/><Folder/></>):<File/>}
            <span>{base(n.path)}</span></button>
          <div className="pr-actions">
            {!n.directory&&<button title="下载原件" onClick={()=>getFile(n.path)}><Download/></button>}
            <button title="重命名或移动" onClick={()=>manage(n,true)}><Pencil/></button>
            <button title="删除" onClick={()=>manage(n,false)}><Trash2/></button>
          </div>
        </div>
        {on&&branch(n.path,depth+1)}
      </div>
    });
  }
  if(!p.open)return null;
  return <>
    <section className={"pr-panel"+(doc?" editing":"")} aria-label="资源管理器" onDrop={e=>{e.preventDefault();e.stopPropagation();if(!busy&&mode==="tree")direct(e.dataTransfer.files)}}>
      <div className="st-row pr-head"><strong>资源管理器</strong><span className="st-spacer"/>
        <button title="刷新目录" onClick={()=>void run(load)}><RotateCw/></button>
        <button title="收起资源管理器" onClick={()=>{if(closeDoc())p.close()}}><X/></button></div>
      {uploading&&<div className="st-row pr-progress"><small role="status">{uploading}</small>
        <button onClick={()=>uploadAbort.current?.abort()}>暂停</button></div>}
      <fieldset disabled={busy}>
      <div className="pr-tabs">
        <button aria-pressed={mode==="tree"} onClick={()=>{if(closeDoc())setMode("tree")}}>文件</button>
        {p.owner&&<button aria-pressed={mode==="server"} onClick={()=>server()}>服务器</button>}
        {p.publish&&<button aria-pressed={mode==="publish"} onClick={()=>{if(closeDoc()){setMode("publish");setOmit([]);setSlug(tree?.sites.find(s=>s.folder===folder)?.slug||"")}}}>发布</button>}
      </div>
      {!doc&&error&&<div role="alert" className="st-error">{error}</div>}
      {!doc&&notice&&<div role="status" className="st-note">{notice}</div>}
      {mode==="tree"&&<>
        <div className="st-row pr-tools"><button onClick={()=>select("")}><FolderRoot/>{p.personal?"私人目录":"工作根目录"}</button><span className="st-spacer"/>
          <button title="新建文件" onClick={()=>create(false)}><FilePlus2/></button>
          <button title="新建文件夹" onClick={()=>create(true)}><FolderPlus/></button>
          <button title="从附件导入" onClick={()=>{if(closeDoc())setMode("import")}}><Paperclip/></button>
        </div>
        <div className="pr-direct">
          <input type="file" hidden multiple ref={picker} onChange={e=>direct(e.target)}/>
          <input type="file" hidden multiple ref={el=>{folderPicker.current=el;el?.setAttribute("webkitdirectory","")}} onChange={e=>direct(e.target)}/>
          <button onClick={()=>picker.current?.click()}><Upload/>上传文件</button>
          <button onClick={()=>folderPicker.current?.click()}><FolderPlus/>导入文件夹</button>
        </div>
        <small className="pr-limit">单文件最大 500 MB · 大文件自动分片，重选原文件续传</small>
        {!uploading&&tree?.pending?.map(t=><div className="st-row pr-progress" key={t.id}>
          <small>{t.path} · 待续传 {sizeText(t.received)} / {sizeText(t.size)}</small>
          <button onClick={()=>void run(async()=>{await studio("projects/transfers/"+t.id+param,undefined,"DELETE");await load();p.refresh()})}>取消上传</button>
        </div>)}
        <div className="pr-tree">{branch("")}
          {!files.length&&<p>还没有项目文件。新建一个文件夹，或把已上传的附件导入这里。</p>}
        </div>
        <div className="pr-root"><small>已选 /{folder}</small>
          <button className="pr-primary" onClick={()=>{if(!closeDoc())return;p.choose(folder);p.close()}}><FolderOpen/>以此目录开始工作</button>
          <small>当前 Agent 目录 /{p.root}</small>
        </div>
      </>}
      {mode==="import"&&<div className="pr-scroll">
        <p>从{p.personal?"私人附件":"当前对话"}复制到 /{folder}。副本单独计入容量。</p>
        <button onClick={p.attach}><Upload/>管理或上传附件</button>
        {p.attachments.map(a=><button key={a.id} onClick={()=>create(false,a)}><File/>{a.name} · {sizeText(a.size)}</button>)}
      </div>}
      {mode==="server"&&<div className="pr-scroll"><p>只读 · 已开放的源码与系统文档。此处内容不会自动发给模型。</p>
        {location&&<><button onClick={()=>server(parent(location))}><ArrowLeft/>上一级</button><small>/{location}</small>
          <form onSubmit={e=>{e.preventDefault();server(location,query)}}><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="输入文件名，回车筛选"/></form></>}
        {mounts.map(n=><button key={n.path} onClick={()=>server(n.path)}>{n.directory?<Folder/>:<File/>}{n.label}</button>)}
        {more&&<p>仅显示前 250 项，请按名称筛选。</p>}
      </div>}
      {mode==="publish"&&<div className="pr-scroll">
        <h3>静态站点</h3>
        {tree?.sites.map(s=><div className="st-row" key={s.slug}>
          <a href={link(s.slug)} target="_blank" rel="noreferrer">{s.slug} <ExternalLink/></a><span className="st-spacer"/>
          <button onClick={()=>{select(s.folder);setSlug(s.slug)}}>更新</button><button onClick={()=>publish(s)}>下线</button></div>)}
        <p>从 /{folder} 发布独立快照。需有 index.html，资源使用相对路径。页面隔离运行，禁止外部请求、表单和后端程序。</p>
        <input value={slug} placeholder="站点名，如 study-demo" onChange={e=>setSlug(e.target.value.trim().toLowerCase())}/>
        <small>arllm.cn{link(slug||"…")}</small>
        {list.map(f=><label key={f.path}><input type="checkbox" checked={!omit.includes(f.path)} onChange={()=>setOmit(omit.includes(f.path)?omit.filter(k=>k!==f.path):[...omit,f.path])}/>{f.path.slice(folder.length+1)} · {sizeText(f.size)}</label>)}
        {!folder&&<p>请先在文件树中选择子目录。</p>}
        <button className="pr-primary" disabled={!/^[a-z0-9][a-z0-9-]{2,39}$/.test(slug)||!list.some(n=>n.path===folder+"/index.html"&&!omit.includes(n.path))}
          onClick={()=>publish()}><Globe2/>{previous?"更新公开版本":"发布到公网"}</button>
      </div>}
      </fieldset>
      {tree&&<div className="pr-cap"><small>总空间　{sizeText(tree.usage)} / {sizeText(tree.quota)}</small>
        {p.personal&&<small>私人空间　{sizeText(tree.personalUsage)} / {sizeText(tree.personalQuota)}</small>}</div>}
    </section>
    {doc&&<section className="pr-editor">
      <header className="st-row"><button title="关闭文件" onClick={closeDoc}><ArrowLeft/></button>
        <span>{dirty?"● ":""}{doc.path}</span><span className="st-spacer"/>
        {doc.readonly?<small>只读</small>:<button className="pr-primary" disabled={busy||!dirty} onClick={save}><Save/>保存</button>}</header>
      {error&&<div className="st-error">{error}</div>}
      {notice&&<div className="st-note">{notice}</div>}
      {mediaType(doc.path)?<MediaPreview name={doc.path} path={"projects/file"+param+"&download=true&path="+encodeURIComponent(doc.path)}/>:<>
      <div className="pr-code"><div aria-hidden="true" ref={lines}>{Array.from({length:Math.min(30000,draft.split("\n").length)},(_,i)=>i+1).join("\n")}</div>
      <textarea aria-label="文件内容" spellCheck={false} onScroll={e=>{if(lines.current)lines.current.scrollTop=e.currentTarget.scrollTop}} value={draft} readOnly={doc.readonly||busy}
        onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{
          if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="s"){e.preventDefault();save()}
          if(e.key==="Tab"&&!e.shiftKey&&!doc.readonly&&!busy){e.preventDefault();const t=e.currentTarget;t.setRangeText("  ",t.selectionStart,t.selectionEnd,"end");setDraft(t.value)}
        }}/>
      </div><footer>UTF-8　{draft.split("\n").length} 行　{sizeText(new Blob([draft]).size)}　{doc.readonly?"只读预览":"Ctrl / ⌘ + S 保存"}</footer></>}
    </section>}
  </>
}
