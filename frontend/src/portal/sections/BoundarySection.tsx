/**
 * 平台边界 + 页脚。
 *
 * 边界三条是平台反复强调的真实约束（能直接提交退税申请吗？ / 数值只出自确定性引擎 /
 * 演示示例不写档案），这里作为官网的"反向卖点"呈现——工具类产品的可信度
 * 来自它承认自己不做什么。
 */
import { ArrowRight, Ban, Cpu, FileLock2 } from "lucide-react";
import { portalAppHref } from "../PortalPage";

const BOUNDARIES = [
  {
    icon: Ban,
    title: "不接电子税务局",
    body: "平台依据你提供的资料进行测算，不会自动调取税务申报记录或代为提交申请。",
  },
  {
    icon: Cpu,
    title: "分数和金额由谁计算？",
    body: "信用分、退税额和净现金流由规则引擎计算，语言模型用于辅助解释。",
  },
  {
    icon: FileLock2,
    title: "示例会保存在我的档案里吗？",
    body: "演示数据仅供浏览。新账户的档案为空，由你自行录入企业资料。",
  },
] as const;

export function BoundarySection() {
  return (
    <section className="portal-section portal-boundary" id="boundary">
      <h2 className="portal-display">使用说明</h2>
      <div className="portal-boundary-grid">
        {BOUNDARIES.map((b) => {
          const Icon = b.icon;
          return (
            <article className="portal-boundary-card portal-reveal" key={b.title}>
              <span className="portal-boundary-icon">
                <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
              </span>
              <h3>{b.title}</h3>
              <p>{b.body}</p>
            </article>
          );
        })}
      </div>
    </section>
  );
}

export function PortalFooter({ authenticated }: { authenticated: boolean }) {
  return (
    <footer className="portal-footer">
      <div className="portal-footer__cta portal-reveal">
        <h2>税无遗策</h2>
        <p>企业财税推演平台</p>
        <a className="portal-button portal-button--primary" href={portalAppHref(authenticated)}>
          {authenticated ? "回到工作台" : "进入平台"}
          <ArrowRight size={16} strokeWidth={2} aria-hidden="true" />
        </a>
      </div>

      <div className="portal-footer__meta">
        <a href="#hero">回到顶部 ↑</a>
        <span><a className="portal-mail" href="https://shanghai.chinatax.gov.cn/bsfw/nszx/hdfk/202511/t478362.html" target="_blank" rel="noopener noreferrer">税务机关答复 · 信用级别要求</a></span>
        <span>
          测算仅供参考，以主管税务机关认定为准。
        </span>
        <span>
          联系邮箱：<a className="portal-mail" href="mailto:19896209412@163.com">19896209412@163.com</a>
        </span>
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
    </footer>
  );
}
