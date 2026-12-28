import { useState } from "react";
import { ArrowDown, ArrowRight, RotateCcw, SlidersHorizontal, ShieldCheck } from "lucide-react";
import { portalAppHref } from "../PortalPage";
import Engraving from "../../components/Engraving";

function ScorePreview() {
  const [loss, setLoss] = useState(35);
  const score = 100 - loss;
  const angle = score * 1.8 - 90;
  return (
    <div className="score-preview">
      <header>
        <strong><SlidersHorizontal size={17} />信用评分模拟</strong>
        <button type="button" onClick={() => setLoss(35)}><RotateCcw size={14}/>重置</button>
      </header>
      <svg className="score-dial" viewBox="0 0 360 192" aria-hidden="true">
        <path d="M37 165 A143 143 0 0 1 323 165" stroke="#dfe7df" strokeWidth="12" fill="none" pathLength="100" />
        <path d="M37 165 A143 143 0 0 1 323 165" stroke="#087360" strokeWidth="12" fill="none" pathLength="100" strokeDasharray={score + ' 100'} />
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
          <text x="180" y="173" fontSize="14">模拟得分</text>
        </g>
      </svg>
      <div className="dial-control">
        <label htmlFor="score-loss">拖动调整扣分 <b>−{loss} 分</b></label>
        <input id="score-loss" type="range" min="0" max="100" value={loss} aria-valuetext={`扣 ${loss} 分，得 ${score} 分`}
          onChange={e => setLoss(e.currentTarget.valueAsNumber)} />
        <output htmlFor="score-loss">起评 100 分 − 扣分 {loss} 分 = <b>{score} 分</b></output>
      </div>
      <p>仅演示扣分计算。实际评价还需核对参评资格、直接判级等条件。</p>
    </div>
  );
}

export function HeroSection({authenticated, onExplore}: { authenticated: boolean; onExplore: () => void }) {
  return (
    <section className="portal-section finance-hero" id="hero">
      <Engraving />
      <div className="hero-editorial">
        <div className="hero-caption">纳税缴费信用　/　增值税留抵退税</div>
        <h1>把信用规则，<br/><em>变成算得清的账</em></h1>
        <p>信用扣分会影响退税吗？先补缴还是先申请？<br className="wide-only"/>逐项核对政策依据，比较不同申请时点的净现金流。</p>
        <div className="hero-tools">
          <a className="portal-button portal-button--primary" href={portalAppHref(authenticated)}>{authenticated ? "回到工作台" : "开始测算"}<ArrowRight size={18}/></a>
          <button type="button" onClick={onExplore}>了解平台<ArrowDown size={16}/></button>
        </div>
        <small><ShieldCheck size={16}/>示例不保存，测算结果仅供复核</small>
        <a className="discuss-link" href="/?page=forum">同业社区　·　向同行提问 <ArrowRight size={15}/></a>
      </div>
      <ScorePreview/>
    </section>
  );
}
