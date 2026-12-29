import { useEffect, useRef, useState } from "react";
import { ArrowRight, ArrowUp, ArrowUpRight, MessageSquareText, Plus, Copy, X } from "lucide-react";
import { portalAppHref } from "../PortalPage";

const email = "19896209412@163.com";
const BOUNDARIES = [
  {
    title: "能直接提交退税申请吗？",
    body: "平台依据你提供的资料进行测算，不会自动调取税务申报记录或代为提交申请。",
  },
  {
    title: "分数和金额由谁计算？",
    body: "信用分、退税额和净现金流由规则引擎计算，语言模型用于辅助解释。",
  },
  {
    title: "示例会保存在我的档案里吗？",
    body: "演示数据仅供浏览。新账户的档案为空，由你自行录入企业资料。",
  },
] as const;


export function BoundarySection() {
  return <section className="portal-section portal-boundary" id="boundary">
    <h2 className="portal-display">使用说明</h2>
    <div>{BOUNDARIES.map((b,i) => (
      <details key={b.title} open={i===0}>
        <summary>{b.title}<Plus size={19}/></summary>
        <p>{b.body}</p>
      </details>
    ))}</div>
  </section>;
}

function Feedback() {
  const dialog=useRef<HTMLDialogElement>(null);
  const [draft,setDraft]=useState("");
  const [status,setStatus]=useState("");
  const [show,setShow]=useState(false);
  useEffect(()=>{
    const observer=new IntersectionObserver(([entry])=>setShow(!entry.isIntersecting));
    const hero=document.getElementById("hero");
    if(hero)observer.observe(hero);
    return ()=>observer.disconnect();
  },[]);
  return <>
    <aside className="portal-tools" aria-label="页面工具" data-show={show}>
      <button aria-label="建议反馈" onClick={()=>dialog.current?.showModal()}><MessageSquareText size={18}/><span>建议反馈</span></button>
      {show && <button aria-label="回到顶部" onClick={()=>{
        history.replaceState(history.state,"",location.pathname+location.search);
        document.getElementById("hero")?.scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
      }}><ArrowUp size={19}/><span>回到顶部</span></button>}
    </aside>
    <dialog className="portal-feedback" aria-label="建议反馈" ref={dialog} onClose={()=>setStatus("")}
      onClick={e=>{if(e.currentTarget===e.target)dialog.current?.close()}}>
      <div>
        <h2>建议反馈<button aria-label="关闭反馈" onClick={()=>dialog.current?.close()}><X size={20}/></button></h2>
        <p>遇到了什么问题？请注明页面和操作步骤，避免填写纳税人识别号等敏感信息。</p>
        <textarea value={draft} aria-label="反馈内容" maxLength={500} onChange={e=>setDraft(e.target.value)} placeholder="我在使用……时"/>
        <button className="copy-address" onClick={async()=>{
          try {await navigator.clipboard.writeText(email);setStatus("邮箱已复制")}
          catch {setStatus("请手动复制邮箱地址")}
        }} aria-label="复制联系邮箱">{email} <Copy size={15}/></button>
        <span role="status">{status}</span>
        <a className="portal-button" href={"mailto:"+email+"?subject="+encodeURIComponent("税无遗策使用反馈")+"&body="+encodeURIComponent(draft)}>
          打开邮箱发送 <ArrowRight size={17}/></a>
      </div>
    </dialog>
  </>;
}

export function PortalFooter({ authenticated }: { authenticated: boolean }) {
  return (
    <footer className="portal-footer">
      <div className="fp-width footer-nav">
        <div>
          <a className="portal-brand" href="#hero">
            <img src="/logo.svg?v=ce1" alt="" className="portal-brand__img"/>
            <span className="portal-brand__name">税无遗策</span>
          </a>
          <p>为中小企业和财税从业者提供信用体检、留抵退税测算与申请方案比较。</p>
        </div>
        <nav aria-label="快捷入口"><h3>快捷入口</h3>
          <a href={portalAppHref(authenticated)}>{authenticated?"回到工作台":"进入平台"}</a>
          <a href="#product">平台演示</a><a href="#journey">信用试算</a>
        </nav>
        <nav aria-label="查询与帮助"><h3>查询与帮助</h3>
          <a href="#showcase">政策文件</a><a href="#boundary">使用说明</a>
          <a title="信用级别要求" href="https://shanghai.chinatax.gov.cn/bsfw/nszx/hdfk/202511/t478362.html" target="_blank" rel="noopener noreferrer">税务机关答复 <ArrowUpRight size={13}/></a>
        </nav>
        <a className="portal-qr" href="/?page=daily">
          <img src="/qr-daily.png" loading="lazy" width="94" height="94" alt="财税日报二维码"/>
          <div><h3>财税日报 <ArrowUpRight size={15}/></h3><p>读政策动态，了解案例中的申报细节。</p></div>
        </a>
        <a className="portal-qr" href="/?page=forum">
          <img src="/qr-forum.png" loading="lazy" width="94" height="94" alt="同业社区二维码"/>
          <div><h3>同业社区 <ArrowUpRight size={15}/></h3><p>{authenticated ? "交流办税经验，讨论工作中的疑问。" : "登录后交流办税经验，讨论申报疑问。"}</p></div>
        </a>
      </div>
      <div className="fp-width footer-credits">
        <p>政策文件可查阅原文，测算仅供参考，以主管税务机关认定为准。</p>
        <a href={"mailto:"+email}>{email}</a><span>© {new Date().getFullYear()} 税无遗策</span>
      </div>
      <div className="portal-filings" aria-label="网站备案">
        <a href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">
          湘ICP备2026061320号-1
        </a>
        <a href="https://beian.mps.gov.cn/#/query/webSearch?code=43018102000777"
          target="_blank" rel="noopener noreferrer">
          <img src="/beian-icon.png" width="18" height="20" alt="公安备案图标"/>
          湘公网安备43018102000777号
        </a>
      </div>
      <Feedback/>
    </footer>
  );
}
