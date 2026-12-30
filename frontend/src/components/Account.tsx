import { useEffect, useRef, useState } from "react";
import { Camera, X } from "lucide-react";
import {desk,errText} from "../api";
import "./account.css";

export type Person={handle:string;name:string;avatar:string;bio:string;mine:boolean;following:boolean};
export type Account=Person&{posts:number;likes:number;followers:number;followingCount:number;active:boolean};

const portraits = new Map<string,Promise<string>>();
function photo(id:string){
  let value=portraits.get(id);
  if(!value){
    value=desk<{url:string}>("/community/avatar/"+id).then(r=>r.url);
    portraits.set(id,value);
    if(portraits.size>64)portraits.delete(portraits.keys().next().value!);
    value.catch(()=>portraits.delete(id));
  }
  return value;
}
export function Avatar({person,size=42}:{person:Pick<Person,"name"|"avatar">;size?:number}){
  const [image,setImage]=useState<{id:string;url:string}>();
  const id=person.avatar;
  useEffect(()=>{
    if(!id)return;
    let current=true;
    photo(id).then(url=>{if(current)setImage({id,url})}).catch(()=>{});
    return ()=>{current=false};
  },[id]);
  const initial=Array.from(person.name.trim())[0]||"我";
  return <span aria-hidden="true" className={"ac-face ac-t"+(initial.codePointAt(0)!%5)}
    style={{width:size,height:size,fontSize:size*.43}}>
    {id&&image?.id===id?<img src={image.url} alt=""/>:initial.toUpperCase()}
  </span>
}

type Crop={image:HTMLImageElement;x:number;y:number;zoom:number};
function draw(el:HTMLCanvasElement,{image,x,y,zoom}:Crop){
  const ctx=el.getContext("2d")!;
  const edge=Math.min(image.naturalWidth,image.naturalHeight)/zoom;
  ctx.fillStyle="#ffffff";ctx.fillRect(0,0,160,160);
  ctx.imageSmoothingQuality="high";
  ctx.drawImage(image,(image.naturalWidth-edge)*x,(image.naturalHeight-edge)*y,edge,edge,0,0,160,160);
  return ctx;
}
function pixels(el:HTMLCanvasElement,crop:Crop){
  const {data}=draw(el,crop).getImageData(0,0,160,160);
  let rgb="";
  for(let i=0;i<data.length;i+=4)rgb+=String.fromCharCode(data[i],data[i+1],data[i+2]);
  return btoa(rgb);
}

export function AccountDialog({initial,close,save}:{initial?:Account;close:()=>void;save:(info:Account)=>void}){
  const modal=useRef<HTMLDialogElement>(null);
  const input=useRef<HTMLInputElement>(null);
  const canvas=useRef<HTMLCanvasElement>(null);
  const [info,setInfo]=useState(initial);
  const [crop,setCrop]=useState<Crop>();
  const [reset,setReset]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    modal.current?.showModal();
    if(!initial)desk<Account>("/community/me").then(setInfo).catch(e=>setError(errText(e)));
  },[]);
  useEffect(()=>{if(crop&&canvas.current)draw(canvas.current,crop)},[crop]);
  async function choose(file?:File){
    if(!file)return;
    setError("");
    if(!["image/jpeg","image/png","image/webp"].includes(file.type)||file.size>10*1024**2){
      setError("请选择 10 MB 以内的 JPG、PNG 或 WebP 图片。");return;
    }
    const url=URL.createObjectURL(file);
    setBusy(true);
    try{
      const image=new Image();image.src=url;await image.decode();
      if(!image.naturalWidth||image.naturalWidth*image.naturalHeight>40000000)throw Error();
      setCrop({image,x:.5,y:.5,zoom:1});setReset(false);
    }catch{setError("无法读取图片，请检查文件或缩小图片尺寸。")}
    finally{URL.revokeObjectURL(url);setBusy(false)}
  }
  async function commit(){
    if(!info||busy)return;
    setBusy(true);setError("");
    try{
      const result=await desk<Account>("/community/me",{name:info.name,bio:info.bio,
        pixels:crop?pixels(canvas.current!,crop):reset?"":undefined});
      save(result);close();
    }catch(e){setError(errText(e))}finally{setBusy(false)}
  }
  return <dialog className="ac-edit" aria-label="账号资料" ref={modal} onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <header><h2>账号资料</h2><button aria-label="关闭" disabled={busy} onClick={close}><X size={19}/></button></header>
    {error&&<p role="alert">{error}</p>}
    {info&&<form onSubmit={e=>{e.preventDefault();void commit()}}>
      <div className="ac-upload">
        {crop?<canvas width={160} height={160} ref={canvas} aria-label="头像裁剪预览"/>:<Avatar person={{name:info.name,avatar:reset?"":info.avatar}} size={84}/>}
        <div><input hidden type="file" accept="image/jpeg,image/png,image/webp" ref={input}
          onChange={e=>{void choose(e.target.files?.[0]);e.target.value=""}}/>
          <button type="button" disabled={busy} onClick={()=>input.current?.click()}><Camera size={16}/>上传头像</button>
          {(crop||(!reset&&info.avatar))&&<button type="button" onClick={()=>{setCrop(undefined);setReset(true)}}>恢复默认</button>}
          <small>JPG、PNG 或 WebP，最大 10 MB</small>
        </div>
      </div>
      {crop&&<div className="ac-zoom">{(["zoom","x","y"] as const).map((k,i)=><label key={k}>
        {["缩放","左右","上下"][i]}<input type="range" value={crop[k]} min={i?0:1} max={i?1:3} step={.01}
        onChange={e=>setCrop({...crop,[k]:Number(e.target.value)})}/></label>)}</div>}
      <label>用户名<span>用于识别账号，不随昵称改变</span><input readOnly value={"@"+info.handle}/></label>
      <label>昵称<span>{info.name.length} / 40</span><input maxLength={40} required value={info.name} onChange={e=>setInfo({...info,name:e.target.value})}/></label>
      <label>个人简介<span>{info.bio.length} / 180</span><textarea rows={3} placeholder="介绍你的工作、研究方向或兴趣" maxLength={180} value={info.bio} onChange={e=>setInfo({...info,bio:e.target.value})}/></label>
      <small>保存后，登录用户可查看以上资料。昵称同步用于平台显示，不影响登录。请勿填写税号或联系方式。</small>
      <footer><button type="button" disabled={busy} onClick={close}>取消</button>
        <button disabled={!info.name.trim()||busy} className="ac-save">{busy?"处理中…":"保存资料"}</button></footer>
    </form>}
  </dialog>
}
