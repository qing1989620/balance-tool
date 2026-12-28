import { Layers3, ArrowRight } from "lucide-react";
import Engraving from "./Engraving";

export default function ProfileGate({onFill}: {onFill:()=>void}) {
  return <div className="case-intro">
    <Engraving/>
    <span><Layers3 size={18}/>企业工作台</span>
    <h1>建立第一份企业档案</h1>
    <p>准备好行业、经营年限、信用记录和留抵税额，即可比较不同方案。企业名称可以留空。</p>
    <button type="button" className="btn" onClick={onFill}>填写企业信息 <ArrowRight size={17}/></button>
    <small>企业档案保存在当前浏览器，测算时会将输入提交给平台处理。</small>
  </div>;
}
