import { useState } from "react";
import { ArrowDown, ArrowRight, RotateCcw, SlidersHorizontal, ShieldCheck } from "lucide-react";
import { portalAppHref } from "../PortalPage";
import Engraving from "../../components/Engraving";

function ScorePreview() {
  const [loss, setLoss] = useState(35);
  const [repair,setRepair] = useState(10);
  const gain = Math.min(loss,repair);
  const score = 100 - loss + gain;
  const angle = score * 1.8 - 90;
  return (
    <div className="score-preview">
      <header>
        <strong><SlidersHorizontal size={17} />信用修复试算</strong>
        <button type="button" onClick={() => {setLoss(35);setRepair(10)}}><RotateCcw size={14}/>重置</button>
      </header>
      <svg className="score-dial" viewBox="0 0 360 192" aria-hidden="true">
        <path d="M37 165 A143 143 0 0 1 323 165" stroke="#dfe7df" strokeWidth="12" fill="none" pathLength="100" />
        <path d="M37 165 A143 143 0 0 1 323 165" stroke="#087360" strokeWidth="12" fill="none" pathLength="100" strokeDasharray={score + ' 100'} />
        <path d="M37 165 A143 143 0 0 1 323 165" stroke="#c8862b" strokeWidth="12" fill="none" pathLength="100" strokeDasharray={`0 ${100-loss} ${gain} 100`} />
        {Array.from({length:101}, (_,i) => (
          <path key={i} d={i%10 ? "M180 35v5" : "M180 35v12"} stroke={i<=score?"#087360":"#abb7af"} strokeWidth={i%10 ? 1 : 2} transform={`rotate(${i*1.8-90} 180 165)`} />
        ))}
        <g transform={`rotate(${angle} 180 165)`}>
          <circle cx="180" cy="22" r="10" fill="#fff" stroke="#087360" strokeWidth="3" />
          <circle cx="180" cy="22" r="5" fill="#cf933b" />
        </g>
        <g textAnchor="middle" fill="#637770" fontSize="13">
          <text x="37" y="186">0</text><text x="323" y="186">100</text>
          <text x="180" y="143" fontSize="71" letterSpacing="-3" fontWeight="600" fill="#0c3932">{score}</text>
          <text x="180" y="173" fontSize="14">修复后模拟得分</text>
        </g>
      </svg>
      <div className="dial-control">
        <label htmlFor="score-loss">原扣分 <b>−{loss} 分</b></label>
        <input id="score-loss" type="range" min="0" max="100" value={loss} aria-valuetext={`扣 ${loss} 分`}
          onChange={e => {const n=e.currentTarget.valueAsNumber;setLoss(n);setRepair(v=>Math.min(n,v))}} />
        <label htmlFor="score-gain">假设可恢复 <b>＋{gain} 分</b></label>
        <input id="score-gain" type="range" min="0" max={loss} disabled={loss===0} value={gain} aria-valuetext={`恢复 ${gain} 分`}
          onChange={e=>setRepair(e.currentTarget.valueAsNumber)}/>
        <output htmlFor="score-loss score-gain" aria-live="polite">起评 100 分　 /　修复前 {100-loss} 分　→　<b>{score} 分</b></output>
      </div>
      <p>示例仅演示分数变化。能否修复、恢复多少分，以税务机关认定为准。</p>
    </div>
  );
}

export function HeroSection({authenticated, onExplore}: { authenticated: boolean; onExplore: () => void }) {
  return (
    <section className="portal-section finance-hero" id="hero">
      <Engraving />
      <div className="hero-editorial">
        <div className="hero-caption">纳税缴费信用　/　增值税留抵退税</div>
        <h1>信用扣了分，<br/><em>退税要等吗？</em></h1>
        <p>按企业的信用记录和留抵余额，比较现在申请、<br className="wide-only"/>修复后申请和继续抵扣三种选择的现金流。</p>
        <div className="hero-tools">
          <a className="portal-button portal-button--primary" href={portalAppHref(authenticated)}>{authenticated ? "回到工作台" : "开始测算"}<ArrowRight size={18}/></a>
          <button type="button" onClick={onExplore}>看推演过程<ArrowDown size={16}/></button>
        </div>
        <small><ShieldCheck size={16}/>示例不保存，测算结果仅供复核</small>
        <a className="discuss-link" href="/?page=forum">去同业社区提问 <ArrowRight size={15}/></a>
      </div>
      <ScorePreview/>
    </section>
  );
}
