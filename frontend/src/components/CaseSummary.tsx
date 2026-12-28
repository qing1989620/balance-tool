import { ClipboardList, FileCheck2 } from "lucide-react";
import type { Profile } from "../types";
import Engraving from "./Engraving";
import { yuan } from "./Field";

export function CaseSummary({ profile, action, loading }: { profile:Profile; action:string; loading:boolean }) {
  return <section className="case-summary">
    <div className="case-cover">
      <Engraving/>
      <span><ClipboardList size={17}/>当前档案</span>
      <h2>{profile.name.trim() || "未命名企业"}</h2>
      <p>{profile.industry}　·　经营 {profile.established_years} 年</p>
    </div>
    <dl>
      <div><dt>期末留抵税额</dt><dd>{yuan(profile.excess_input_credit)} 元</dd></div>
      <div><dt>新增留抵税额</dt><dd>{yuan(profile.new_excess_credit)} 元</dd></div>
      <div><dt>进项构成比例</dt><dd>{Number((profile.input_ratio * 100).toFixed(4))}%</dd></div>
      <div><dt>已选扣分记录</dt><dd>{profile.deductions.length} 条</dd></div>
    </dl>
    <footer role="status"><FileCheck2 size={17}/>{loading ? "正在核对资料，请稍候…" : "请核对输入，点击「" + action + "」查看结果。"}</footer>
  </section>;
}
