/**
 * 首屏：深蓝底 + 金色高亮 + 衬线大标题 + 真实产品截图。
 *
 * 右侧截图是平台真实运行画面（真实引擎对演示档案算出的 65 分 / C 级），
 * 配合滚动做视差与轻微倾斜——参考站用产品录屏，我们用真实截图卡。
 * 动效：逐字显现（SplitText）+ 流光（ShimmerText）+ 乱码解码（ScrambleText）
 * + 弹簧数字 + 滚动缩放。
 */
import { ArrowRight, ShieldCheck, ScanLine } from "lucide-react";
import { portalAppHref } from "../PortalPage";
import { ScrambleText, ShimmerText, SplitText, AnimatedNumber, Parallax } from "../../motion";

const METRICS = [
  { value: 29, label: "份政策原文", sub: "自动检测原文变化" },
  { value: 113, label: "项回归测试", sub: "规则口径被测试锁住" },
  { value: 15, label: "个推演页面", sub: "信用 · 退税 · 现金流" },
] as const;

export function HeroSection({
  authenticated,
  onExplore,
}: {
  authenticated: boolean;
  onExplore: () => void;
}) {
  const appHref = portalAppHref(authenticated);

  return (
    <section className="portal-section portal-hero" id="hero">
      <span className="portal-stroke" data-stroke-parallax="1" aria-hidden="true">
        CREDIT&nbsp;REFUND
      </span>
      <span className="portal-stroke portal-stroke--back" data-stroke-parallax="-1" aria-hidden="true">
        留抵退税
      </span>

      <div className="portal-hero-grid">
        <div className="portal-hero-copy">
          <p className="portal-kicker portal-reveal">
            <ScrambleText text="纳税缴费信用 × 增值税留抵退税" />
          </p>

          <h1 className="portal-hero-title">
            <span className="portal-hero-line">
              <SplitText text="把信用规则，" step={54} />
            </span>
            <span className="portal-hero-line portal-hero-line--accent">
              <SplitText text="变成算得清的账" step={54} delay={260} />
              <ShimmerText className="portal-hero-shimmer">变成算得清的账</ShimmerText>
            </span>
          </h1>

          <p className="portal-hero-sub portal-reveal">
            填四个数，平台按《纳税缴费信用管理办法》与留抵退税公告逐条推演：
            扣在哪、能退多少、先补缴还是先申请。不接电子税务局，
            数值全部出自可复算的确定性引擎。
          </p>

          <div className="portal-hero-actions portal-reveal">
            <a className="portal-button portal-button--primary" href={appHref}>
              {authenticated ? "回到工作台" : "免费开始测算"}
              <ArrowRight size={16} strokeWidth={2} aria-hidden="true" />
            </a>
            <button className="portal-button portal-button--ghost" type="button" onClick={onExplore}>
              看平台能做什么
            </button>
          </div>

          <dl className="portal-metrics portal-reveal">
            {METRICS.map((m) => (
              <div className="portal-metric" key={m.label}>
                <dt>
                  <AnimatedNumber value={m.value} mode="spring" format={(n) => Math.round(n).toString()} />
                </dt>
                <dd>
                  <strong>{m.label}</strong>
                  <span>{m.sub}</span>
                </dd>
              </div>
            ))}
          </dl>

          <div className="portal-hero-notes portal-reveal">
            <span>
              <ShieldCheck size={14} strokeWidth={2} aria-hidden="true" />
              演示示例不写入档案，注册用户档案为空
            </span>
            <span>
              <ScanLine size={14} strokeWidth={2} aria-hidden="true" />
              支持报表照片扫描录入（百度 OCR）
            </span>
          </div>
        </div>

        {/* 真实产品截图：视差 + 微倾，金框「实」起来 */}
        <Parallax range={26} className="portal-hero-visual-wrap">
          <figure className="portal-hero-visual portal-reveal">
            <figcaption className="portal-hero-visual__tag">
              <i />真实运行画面
            </figcaption>
            <img
              src="/screenshots/app-credit.png"
              alt="信用体检页真实截图：65 分 C 级，预计少获得退税 740.0 万"
              loading="eager"
            />
            <div className="portal-hero-visual__badges">
              <span>
                <b>65.0</b>信用得分
              </span>
              <span className="is-gold">
                <b>−740.0 万</b>预计少获得退税
              </span>
            </div>
          </figure>
        </Parallax>
      </div>

      <button
        className="portal-scroll-hint"
        type="button"
        onClick={onExplore}
        aria-label="向下滚动查看平台能力"
      >
        <span className="portal-scroll-hint__track" aria-hidden="true">
          <span className="portal-scroll-hint__dot" />
        </span>
        往下滚
      </button>
    </section>
  );
}
