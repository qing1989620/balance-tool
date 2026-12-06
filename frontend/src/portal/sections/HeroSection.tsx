/**
 * 首屏。
 *
 * 动效家族（对照清单）：逐字显现（SplitText）+ 流光（ShimmerText）+
 * 乱码解码（ScrambleText）+ 打字机（useTypewriter）+ 模糊显现（Reveal blur）
 * + 滚动缩放（ScrollZoom）+ 空心描边字视差（gsap scrub）。
 * 文案全部来自平台真实能力与真实数字，没有编造的"服务 X 万家企业"。
 */
import { ArrowRight, ShieldCheck, ScanLine } from "lucide-react";
import { portalAppHref } from "../PortalPage";
import { ScrambleText, ShimmerText, SplitText, AnimatedNumber, ScrollZoom } from "../../motion";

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
      {/* 背景空心描边字：gsap 横向视差（PortalPage 里的 data-stroke-parallax 统一驱动） */}
      <span className="portal-stroke" data-stroke-parallax="1" aria-hidden="true">
        CREDIT&nbsp;REFUND
      </span>
      <span className="portal-stroke portal-stroke--back" data-stroke-parallax="-1" aria-hidden="true">
        留抵退税
      </span>

      <ScrollZoom min={0.96} className="portal-hero-inner">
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
      </ScrollZoom>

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
