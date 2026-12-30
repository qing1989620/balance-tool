import {useEffect,useState} from "react";
import {errText,studioFile} from "../api";
const formats:Record<string,string>={png:"image/png",jpg:"image/jpeg",jpeg:"image/jpeg",gif:"image/gif",webp:"image/webp",pdf:"application/pdf"};
export const mediaType=(name:string)=>formats[name.split(".").pop()?.toLowerCase()||""];

export function MediaPreview({name,path}:{name:string;path:string}){
  const [url,setUrl]=useState("");
  const [error,setError]=useState("");
  const mime=mediaType(name);
  useEffect(()=>{
    let live=true,src="";
    setError("");setUrl("");
    void studioFile(path).then(async r=>{
      if(Number(r.headers.get("content-length"))>100*1024**2)throw Error("文件超过预览大小，请下载查看。");
      const data=await r.blob();
      if(!live)return;
      src=URL.createObjectURL(data.slice(0,data.size,mime));
      setUrl(src);
    }).catch(e=>{if(live)setError(errText(e))});
    return ()=>{live=false;if(src)URL.revokeObjectURL(src)};
  },[path,mime]);
  return <div className="st-media-view">
    {error?<div role="alert">{error}</div>:!url?"正在读取文件…":mime==="application/pdf"?
      <object type="application/pdf" data={url} aria-label={name}><a href={url} download={name}>下载 PDF 查看</a></object>:
      <img src={url} alt={name} onError={()=>setError("图片格式无法预览，请下载原件")}/>}
  </div>
}
