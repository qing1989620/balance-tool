/**
 * 平台边界 + 页脚。
 *
 * 边界三条是平台反复强调的真实约束（不接电子税务局 / 数值只出自确定性引擎 /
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
    title: "规则引擎计算",
    body: "信用分、退税额和净现金流由规则引擎计算，语言模型用于辅助解释。",
  },
  {
    icon: FileLock2,
    title: "示例与档案严格分离",
    body: "演示案例标注「非真实企业数据」且不落库；新注册用户档案为空，一切从你自己的数字开始。",
  },
] as const;

export function BoundarySection() {
  return (
    <section className="portal-section portal-boundary" id="boundary">
      <span className="portal-stroke portal-stroke--back" data-stroke-parallax="-1" aria-hidden="true">
        边界即承诺
      </span>

      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">平台边界</p>
        <h2 className="portal-display">
          先说清楚<em>不做什么</em>
        </h2>
      </header>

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
        <h2>用你自己的数字，试一次完整推演</h2>
        <p>企业名称可留空。请按实际情况核对行业、信用记录和留抵税额。</p>
        <a className="portal-button portal-button--primary" href={portalAppHref(authenticated)}>
          {authenticated ? "回到工作台" : "免费开始测算"}
          <ArrowRight size={16} strokeWidth={2} aria-hidden="true" />
        </a>
      </div>

      <div className="portal-footer__meta">
        <span>税无遗策 · 政策适配与利益推演</span>
        <span><a className="portal-mail" href="https://shanghai.chinatax.gov.cn/bsfw/nszx/hdfk/202511/t478362.html" target="_blank" rel="noopener noreferrer">税务机关答复 · 信用级别要求</a></span>
        <span>
          等级与金额均为预计结果，以主管税务机关认定为准；平台不替代专业判断
        </span>
        <span>
          联系邮箱：<a className="portal-mail" href="mailto:19896209412@163.com">19896209412@163.com</a>
        </span>
        <span>
          <a
            className="portal-mail"
            href="https://beian.miit.gov.cn/"
            target="_blank"
            rel="noopener noreferrer"
          >
            湘ICP备2026061320号-1
          </a>
        </span>
      </div>
    </footer>
  );
}
