import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Check, ChevronRight, CircleAlert, Clock3, DatabaseBackup, GitBranch, History, RefreshCw, Server, ShieldCheck, X } from "lucide-react";
import { api, errText } from "../api";
import "./adminOps.css";

export const levels={
  read:["只读诊断","查询状态、版本和任务记录，不改动代码或服务。"],
  platform:["平台运维","管理本站发布、备份、回滚、接口及政策监测。"],
  host:["整机运维","含平台运维，可维护主机 Web、DNS、时钟和日志等服务。"]
};
export type OpsLevel=keyof typeof levels;
export const toolNames:Record<string,string>={list_files:"目录列表",read_file:"读取文件",propose_file:"文件建议",propose_folder:"目录建议",status:"资源状态",health:"连通性",timeline:"发布记录",remote:"GitHub",inspect:"主机服务"};
export const formatAnswer=(text:string)=>text.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/g).map((part,i)=>
  part.startsWith("**")?<strong key={i}>{part.slice(2,-2)}</strong>:part.startsWith("`")?<code key={i}>{part.slice(1,-1)}</code>:part);
export type OpsState = {
  services: Record<string,string>; cores: number; load: number[]; uptime: number;
  memory: number; available: number; disk: number; free: number;
  release: {current?:string; previous?:string; remote?:string; checked?:number; backup?:number; published?:number};
  ceiling:OpsLevel; grant:{level:OpsLevel;until:number}; modelName?:string;
  catalogue: {id:string;name:string;description:string;level:OpsLevel}[];
  pending: {id:string;action:string;created:number}[];
  recent: {time:number;actor:string;action:string;outcome:string;request:string}[];
  jobs: {task:string;time:number;status:string;detail:string}[]; model:boolean;
};
export type OpsReply = {status?:string;text:string; action?:string;model?:string;tools?:string[];required?:OpsLevel};
const when=(s?:number)=>s?new Date(s*1000).toLocaleString("zh-CN",{hour12:false}):"暂无记录";
const gb=(v:number)=>(v/1024**3).toFixed(2)+" GB";
const status:Record<string,string>={done:"已完成",running:"进行中",failed:"失败",started:"开始调度",confirmed:"已确认",approved:"已批准",pending:"待审批",cancelled:"已取消",rejected:"已拒绝",succeeded:"已受理",invalid:"已失效",denied:"已拦截",granted:"已授权",revoked:"已收回",expired:"已到期"};
const services:Record<string,string>={"tax-api.service":"后端 API","nginx.service":"Nginx","tax-policy-watch.timer":"政策监测","tax-update.timer":"自动更新"};

export default function AdminOps(){
  const [target,setTarget]=useState<OpsLevel|null>(null);
  const [data,setData]=useState<OpsState|null>(null);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const [pick,setPick]=useState("");
  const [audit,setAudit]=useState(false);
  const [connection,setConnection]=useState("");
  const refresh=useCallback(async()=>{
    try{ setData(await api.opsState());setConnection(""); }
    catch(e){setConnection(errText(e));}
  },[]);
  useEffect(()=>{
    void refresh();
    const timer=window.setInterval(()=>{if(!document.hidden)void refresh();},10000);
    return ()=>window.clearInterval(timer);
  },[refresh]);
  const perform=async(fn:()=>Promise<OpsReply>)=>{
    if(busy)return;
    setBusy(true);setError("");setNotice("");
    try{
      const reply=await fn();
      setNotice(reply.status==="pending"?(reply.action||"操作")+"已加入审批，请核对后确认。":reply.text);
      setPick("");setTarget(null);
    }catch(e){setError(errText(e));}
    finally{await refresh();setBusy(false);
      document.querySelector(".ops-agent")?.scrollIntoView({block:"nearest"});}
  };
  const level=data?.grant?.level||"read";
  const choose=(next:OpsLevel)=>{
    setTarget(null);setPick("");setError("");setNotice("");
    if(next==="read")void perform(()=>api.opsScope(next));
    else setTarget(next);
    document.querySelector(".ops-levels")?.scrollIntoView({block:"center"});
  };
  const plan=(value:string)=>{
    const item=data?.catalogue.find(t=>"/"+t.id===value);
    if(item&&item.level!=="read"&&level!=="host"&&level!==item.level){choose(item.level);return;}
    void perform(()=>api.opsChat(value));
  };
  const decide=(id:string,approve:boolean)=>void perform(()=>api.opsDecision(id,approve));
  const name=(id:string)=>id==="auto"?"定时发布检查":id==="inspect"?"主机诊断":id.startsWith("scope_")?levels[id.slice(6) as OpsLevel]?.[0]:data?.catalogue.find(t=>t.id===id)?.name||id;
  const current=data?.release.current;
  const pending=data?.pending.find(a=>a.id===pick);
  const latest=data?.jobs[0];
  const updateAvailable=current&&data?.release.remote&&current!==data.release.remote;
  const auto=data?.services["tax-update.timer"]==="active";
  const panel=(ids:string[])=>ids.map(id=>{
    const item=data?.catalogue.find(t=>t.id===id);
    return item&&<button title={Object.keys(levels).indexOf(item.level)>Object.keys(levels).indexOf(data!.ceiling)?"当前账号未获此权限":item.description} key={id} className="ops-action" disabled={busy||!!connection||Object.keys(levels).indexOf(item.level)>Object.keys(levels).indexOf(data!.ceiling)||(id==="rollback"&&!data?.release.previous)||data?.pending.some(p=>p.action===item.name)||(latest?.task===id&&latest.status==="running")} onClick={()=>plan("/"+id)}>
      <span><strong>{item.name}</strong><small>{item.description}</small></span><ChevronRight size={17}/>
    </button>;
  });
  return <div className="ops">
    <section className="card ops-head">
      <div className="ops-title"><Server size={19}/><h2>生产服务器</h2><span>arllm.cn</span>
        <button className="btn btn-ghost" onClick={()=>void refresh()}><RefreshCw size={14}/> 刷新</button>
        <a className="btn btn-ghost" rel="noopener noreferrer" target="_blank" href="https://ecs.console.aliyun.com/">阿里云主机管理 <ArrowUpRight size={15}/></a>
      </div>
      <p className="muted">在这里执行常用维护。需要终端或管理主机文件时，进入阿里云实例列表，选择远程连接并登录 Workbench。</p>
      {connection&&<div className="callout bad" role="alert">{connection}</div>}
      {!data&&!connection&&<p role="status">正在获取主机状态…</p>}
      {data&&<>
        <div className="ops-services">{Object.entries(data.services).map(([id,state])=><span key={id} className={state==="active"?"ok":""}><i/>{services[id]||id} · {state==="active"?"运行中":state==="inactive"?"已停止":state}</span>)}</div>
        <div className="ops-resources">{[
          ["系统负载",data.load[0].toFixed(2),data.cores+" 核 · 近 1 分钟",data.load[0]/data.cores],
          ["内存占用",gb(data.memory-data.available),"可用 "+gb(data.available),1-data.available/data.memory],
          ["磁盘已用",gb(data.disk-data.free),"剩余 "+gb(data.free),1-data.free/data.disk],
          ["运行时长",Math.floor(data.uptime/86400)+" 天 "+Math.floor(data.uptime/3600%24)+" 小时","主机自上次启动以来",null]
        ].map(([label,value,sub,r])=><div key={String(label)}><span>{label}</span><strong>{value}</strong><small>{sub}</small>{typeof r==="number"&&<progress max={1} value={r}/>}</div>)}</div>
      </>}
    </section>
    {data&&<>
      <section className="card ops-agent">
        <h2>权限与审批</h2>
        <div className="ops-levels" role="group" aria-label="权限上限">
          {(Object.keys(levels) as OpsLevel[]).map(id=><button key={id} aria-pressed={level===id} disabled={busy||level===id||Object.keys(levels).indexOf(id)>Object.keys(levels).indexOf(data.ceiling)}
            onClick={()=>choose(id)}><b>{levels[id][0]}{level===id?" · 当前":""}</b><small>{levels[id][1]}</small></button>)}
        </div>
        <small>自动按任务选择所需权限，上限为{levels[level][0]}。{level!=="read"?"本次授权至 "+new Date(data.grant.until).toLocaleTimeString()+"，到期恢复只读。":"后台定时发布按独立开关运行。"}切换档位会撤销未批准的任务。</small>
        {target&&<form className="ops-confirm" onSubmit={e=>{e.preventDefault();void perform(()=>api.opsScope(target));}}>
          <strong><ShieldCheck size={16}/> 授权本次登录使用「{levels[target][0]}」15 分钟</strong>
          <span>{levels[target][1]}授权后需重新发起操作，变更仍需复核。</span>

          <button className="btn" disabled={busy||!!connection}>确认授权</button>
          <button type="button" className="btn btn-ghost" onClick={()=>{setTarget(null);}}>取消</button>
        </form>}
        {latest&&<div className="ops-latest" role="status">
          <Clock3 size={15}/><b>最近任务 · {name(latest.task)}</b>
          <span className={"badge "+(latest.status==="failed"?"bad":latest.status==="done"?"good":"")}>{status[latest.status]||latest.status}</span>
          <span>{latest.detail}</span><time>{when(latest.time)}</time>
        </div>}
        {notice&&<div role="status" className="callout good">{notice}</div>}
        {error&&<div role="alert" className="callout bad">{error}</div>}
        {data.pending.length>0&&<div className="ops-queue"><h3><ShieldCheck size={16}/> 待审批 · {data.pending.length}</h3>
          {data.pending.map(p=><div className="ops-item" key={p.id}><strong>{p.action}</strong><small>截止 {new Date(Math.min(p.created+900000,data.grant.until||Infinity)).toLocaleTimeString()}</small>
            <button className="btn btn-ghost" disabled={busy} onClick={()=>decide(p.id,false)}><X size={14}/> 取消</button>
            <button className="btn" disabled={busy} onClick={()=>{setTarget(null);setPick(p.id);}}>复核</button></div>)}
        </div>}
        {pending&&<form className="ops-confirm" onSubmit={e=>{e.preventDefault();decide(pending.id,true);}}>
          <strong><CircleAlert size={16}/> 确认在生产环境执行「{pending.action}」</strong>
          <span>{data.catalogue.find(t=>t.name===pending.action)?.description}</span>

          <button className="btn" disabled={busy||!!connection}><Check size={15}/> 批准执行</button>
          <button type="button" className="btn btn-ghost" onClick={()=>{setPick("");}}>返回</button>
        </form>}
      </section>
      <div className="ops-pair">
        <section className="card"><h2><GitBranch size={18}/> 版本与发布{updateAvailable&&<small>检测到版本差异</small>}</h2>
          <p>main · 当前 <b>{current?.slice(0,8)||"未知"}</b>　远端 {data.release.remote?.slice(0,8)||"待检查"}　上一版 {data.release.previous?.slice(0,8)||"暂无"}</p>
          <small>上次检查　{when(data.release.checked)}<br/>上次发布　{when(data.release.published)}</small>
          {panel(["check","deploy",auto?"pause":"enable","rollback"])}
        </section>
        <section className="card"><h2><DatabaseBackup size={18}/> 服务与数据</h2>
          <p>在线备份 · 接口维护 · 政策原文监测</p>
          <small>上次平台备份　{when(data.release.backup)}<br/>回滚仅恢复程序，保留业务数据。</small>
          {panel(["backup","restart","policies","status"])}
        </section>
      </div>
      <section className="card">
        <h2><Server size={18}/> 主机服务 <small>整机运维权限</small></h2>
        <div className="ops-host">{panel(["reload","webrestart","dnsflush","timesync","journal","scheduler","syslog"])}</div>
      </section>
      <section className="card">
        <div className="ops-switch"><button aria-pressed={!audit} onClick={()=>setAudit(false)}><Clock3 size={16}/> 任务记录</button><button aria-pressed={audit} onClick={()=>setAudit(true)}><History size={16}/> 审批与调度</button></div>
        <div className="admin-table-wrap"><table className="tbl admin-table"><thead><tr><th>时间</th><th>操作</th><th>状态</th><th>{audit?"操作人 / 请求编号":"执行结果"}</th></tr></thead>
          <tbody>{(audit?data.recent:data.jobs).map((it,i)=>{
            const event="actor" in it; const state=event?it.outcome:it.status;
            return <tr key={i}><td>{when(event?it.time/1000:it.time)}</td><td>{name(event?it.action:it.task)}</td>
              <td><span className={"badge "+(state==="failed"?"bad":state==="done"?"good":"")}>{status[state]||state}</span></td>
              <td>{event?(it.actor.slice(0,8)+" / "+(it.request?.slice(0,10)||"—")):it.detail}</td></tr>;
          })}</tbody></table></div>
        {!(audit?data.recent:data.jobs).length&&<p className="muted">尚无记录</p>}
      </section>
    </>}
  </div>;
}
