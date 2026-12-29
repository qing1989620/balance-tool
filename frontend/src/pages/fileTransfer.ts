import {ApiError, studio, studioFile} from "../api";

export const partSize=8*1024**2;
export const fileLimit=500*1024**2;
export const sizeText=(n:number)=>n>=1024**3?(n/1024**3).toFixed(2)+" GB":n>=1024**2?
  (n/1024**2).toFixed(2)+" MB":n>=1024?Math.ceil(n/1024)+" KB":n+" B";
export type Progress={name:string;stage:string;done:number;total:number};
export type Receipt={id:string;received:number;sha256:string};

export async function transferFile(target:string|{path:string;personal:boolean},file:File,signal:AbortSignal,show:(value:Progress)=>void,expected?:string){
  if(!file.size||file.size>fileLimit)throw Error("请选择非空文件，单个文件最大 500 MB");
  const base=typeof target==="string"?"threads/"+target:"projects";
  const params=typeof target==="string"?"":"?personal="+target.personal+"&path="+encodeURIComponent(target.path);
  const uploadPath=base+(params?"/local"+params:"/files");
  const report=(stage:string,done:number)=>show({name:file.name,stage,done,total:file.size});
  const hashes:string[]=[];
  for(let pos=0;pos<file.size;pos+=partSize){
    signal.throwIfAborted();
    report("计算校验值",pos);
    const bytes=await file.slice(pos,pos+partSize).arrayBuffer();
    const sha=await crypto.subtle.digest("SHA-256",bytes);
    hashes.push(Array.from(new Uint8Array(sha),b=>b.toString(16).padStart(2,"0")).join(""));
  }
  signal.throwIfAborted();
  let receipt=await studio<Receipt>(base+"/transfers"+params,{name:file.name,size:file.size,hashes,resume:expected});
  while(receipt.received<file.size){
    signal.throwIfAborted();
    const pos=receipt.received;
    const part=file.slice(pos,pos+partSize);
    for(let i=0;;i++){
      report(i?"重试 "+i+" / 3":"正在上传",pos);
      const timeout=AbortSignal.timeout(120000);
      try{
        const response=await studioFile(uploadPath,part,{id:receipt.id,offset:pos,signal:AbortSignal.any([signal,timeout])});
        const next:Receipt=await response.json();
        if(next.id!==receipt.id||next.received<=pos||next.received>file.size)throw Error("服务器返回的进度异常");
        receipt=next;
        break;
      }catch(e){
        if(signal.aborted||i>=3||(e instanceof ApiError&&e.status<500&&e.status!==429))throw e;
        await new Promise(resolve=>setTimeout(resolve,800*2**i));
        signal.throwIfAborted();
      }
    }
  }
  if(!receipt.sha256)throw Error("服务器未返回完整文件校验结果");
  report("已校验",file.size);
  return receipt;
}
