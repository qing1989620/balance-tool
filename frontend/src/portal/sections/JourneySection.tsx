import { useState } from "react";
import { RotateCcw, ArrowUpRight } from "lucide-react";

const steps=[
  ["建立档案","模拟企业经营 6 年，期末留抵和新增留抵均为 740 万元，进项构成比例为 100%。"],
  ["核对信用","示例按 100 分起评，7 个月的欠缴记录共扣 35 分，模拟得分 65 分。原档案未满足信用级别条件。"],
  ["比较现金流","假设补缴后修复生效，且其他条件均满足，预计退税 740 万元。扣除 5 万元补缴成本，本例净现金流为 735 万元。"]
];

export function JourneySection(){
  const [loss,setLoss]=useState(35);
  const [gain,setGain]=useState(10);
  const [step,setStep]=useState(1);
  return <section id="journey" className="trial">
    <div className="fp-width">
      <div className="scenario">
        <p className="portal-kicker">信用试算</p><h2 className="portal-display">信用修复前后</h2>
        <p>拖动滑杆，看看扣分与恢复分值的变化。<br/>分数仅作示意，实际级别还取决于其他评价条件。</p>
        <h3>制造企业案例 <small>固定示例</small></h3>
        <div role="group" aria-label="案例步骤">
          {steps.map(([label],i)=><button key={i} aria-pressed={step===i} onClick={()=>setStep(i)}>{label}</button>)}
        </div>
        <p className="scenario-text" aria-live="polite" key={step}>{steps[step][1]}</p>
        <a href="/?page=decision">比较申请方案 <ArrowUpRight size={16}/></a>
      </div>
      <div className="trial-ledger">
        <header>模拟得分<button onClick={()=>{setLoss(35);setGain(10)}}><RotateCcw size={14}/>重置</button></header>
        <div className="trial-result" aria-live="polite"><strong>{100-loss+gain}</strong>分<span>修复前 {100-loss} 分</span></div>
        <div className="trial-rule"><i style={{width:100-loss+"%"}}/><b style={{width:gain+"%"}}/></div>
        <div className="trial-ticks"><span>0</span><span>50</span><span>100</span></div>
        <label htmlFor="score-loss">原扣分<b>−{loss} 分</b></label>
        <input id="score-loss" type="range" min={0} max={100} value={loss} onChange={e=>{const n=e.currentTarget.valueAsNumber;setGain(Math.min(n,gain));setLoss(n)}}/>
        <label htmlFor="score-gain">假设可恢复<b>＋{gain} 分</b></label>
        <input id="score-gain" type="range" min={0} max={loss} disabled={!loss} value={gain} onChange={e=>setGain(e.currentTarget.valueAsNumber)}/>
        <output htmlFor="score-loss score-gain">起评 100 分 − {loss} 分 ＋ {gain} 分 = {100-loss+gain} 分</output>
      </div>
    </div>
  </section>;
}
