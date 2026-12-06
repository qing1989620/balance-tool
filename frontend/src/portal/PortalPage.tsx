/**
 * 官网（对外落地页）。
 *
 * 结构与动效骨架参照 pfx43/zhishi-web 的 portal（bamborder.com 的落地页）：
 * Lenis 平滑滚动 + GSAP ScrollTrigger，区块 = Hero → 能力 → 推演旅程 →
 * 政策展示 → 平台边界 → 页脚；右侧章节导轨 + 顶部导航联动。
 *
 * 与参考实现的有意差异：
 * - 不做整屏滑动锁轮（他们 Hero 用 Observer 劫持滚轮），税务工具站
 *   需要的是"一眼看懂、随手滚动"，滚轮劫持反而挡路；
 * - 不用他们的 slide-deck，Hero 用文字动效家族（逐字 / 乱码解码 / 打字机 / 流光）；
 * - 全部数字与政策均为平台真实数据，不编造用户量、好评率这类营销数字。
 *
 * 动效清单覆盖（21 项）：
 * 01 缓动/弹簧  02 按行显现/交错/模糊/流光  03 逐字/乱码解码/打字机
 * 04 平滑滚动/滚动触发/滚动联结/视差  05 固定式滚动叙事/滚动缩放
 * 06 横向滚动/滚动吸附/跑马灯
 */
import { useCallback, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import { PortalNav } from "./components/PortalNav";
import { ChapterRail } from "./components/ChapterRail";
import { HeroSection } from "./sections/HeroSection";
import { FeaturesSection } from "./sections/FeaturesSection";
import { ProductSection } from "./sections/ProductSection";
import { JourneySection } from "./sections/JourneySection";
import { ShowcaseSection } from "./sections/ShowcaseSection";
import { BoundarySection, PortalFooter } from "./sections/BoundarySection";
import { DecorStage, ChartRise, TierSteps, LedgerPage } from "./decor/TaxArt";
import "./portal.css";

gsap.registerPlugin(ScrollTrigger);

export const PORTAL_CHAPTERS = [
  { id: "hero", label: "首页" },
  { id: "features", label: "平台能力" },
  { id: "product", label: "产品实况" },
  { id: "journey", label: "推演旅程" },
  { id: "showcase", label: "政策底座" },
  { id: "boundary", label: "平台边界" },
] as const;

export type PortalChapterId = (typeof PORTAL_CHAPTERS)[number]["id"];

/** 进入平台的入口：未登录去登录页，已登录直接进工作台。 */
export function portalAppHref(authenticated: boolean): string {
  return authenticated ? "/?page=dashboard" : "/?page=login";
}

export default function PortalPage({ authenticated }: { authenticated: boolean }) {
  const pageRef = useRef<HTMLElement | null>(null);
  const sectionRefs = useRef<Record<string, HTMLElement | null>>({});
  const lenisRef = useRef<Lenis | null>(null);
  const [activeChapter, setActiveChapter] = useState(0);
  const [reducedMotion, setReducedMotion] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );

  useEffect(() => {
    document.title = "税无遗策 — 把纳税信用规则，变成算得清的账";
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setReducedMotion(media.matches);
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  const scrollToTargetY = useCallback(
    (targetY: number) => {
      if (lenisRef.current && !reducedMotion) {
        lenisRef.current.scrollTo(targetY, { duration: 0.92 });
      } else {
        window.scrollTo({ top: targetY, behavior: reducedMotion ? "auto" : "smooth" });
      }
    },
    [reducedMotion],
  );

  const scrollToChapter = useCallback(
    (index: number) => {
      if (index === 0) {
        scrollToTargetY(0);
        return;
      }
      const id = PORTAL_CHAPTERS[index]?.id;
      const el = id ? sectionRefs.current[id] : null;
      if (!el) return;
      scrollToTargetY(el.getBoundingClientRect().top + window.scrollY);
    },
    [scrollToTargetY],
  );

  // 深链支持：/#features 这类锚点必须自己处理——
  // 浏览器的原生锚点滚动只发生在首次加载时，那时懒加载的官网还没渲染出来；
  // 而 Lenis 接管后又会吞掉原生的锚点滚动。
  useEffect(() => {
    const hash = window.location.hash.slice(1);
    if (!hash || !PORTAL_CHAPTERS.some((c) => c.id === hash)) return;
    const timer = window.setTimeout(() => {
      const el = document.getElementById(hash);
      if (!el) return;
      if (reducedMotion) {
        el.scrollIntoView({ behavior: "auto", block: "start" });
      } else {
        lenisRef.current?.scrollTo(el, { immediate: true });
        ScrollTrigger.refresh();
      }
    }, 120);
    return () => window.clearTimeout(timer);
  }, [reducedMotion]);

  // Lenis 平滑滚动：与参考实现同款参数（0.95s、指数缓出）
  useEffect(() => {
    if (reducedMotion) return;
    const lenis = new Lenis({ duration: 0.95, smoothWheel: true, syncTouch: false });
    lenisRef.current = lenis;
    // 关键：Lenis 接管滚动后，ScrollTrigger 不会自动感知位置变化，
    // 必须显式同步（参考实现同款）。漏了这行所有 reveal 永远停在 opacity:0。
    lenis.on("scroll", ScrollTrigger.update);
    let raf = 0;
    const loop = (time: number) => {
      lenis.raf(time);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      lenis.destroy();
      lenisRef.current = null;
    };
  }, [reducedMotion]);

  // 统一动效：入场显现 / 背景空心字视差 / 深度视差（照搬参考实现的三个 pattern）
  useEffect(() => {
    if (reducedMotion || !pageRef.current) return;
    const ctx = gsap.context(() => {
      gsap.utils.toArray<HTMLElement>(".portal-reveal").forEach((el) => {
        gsap.fromTo(
          el,
          { y: 26, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.72,
            ease: "power3.out",
            scrollTrigger: { trigger: el, start: "top 90%", once: true },
          },
        );
      });

      gsap.utils.toArray<HTMLElement>("[data-stroke-parallax]").forEach((el) => {
        const dir = Number(el.dataset.strokeParallax || 1);
        gsap.fromTo(
          el,
          { xPercent: -4 * dir },
          {
            xPercent: 6 * dir,
            ease: "none",
            scrollTrigger: {
              trigger: el.closest(".portal-section") ?? el,
              start: "top bottom",
              end: "bottom top",
              scrub: 0.6,
            },
          },
        );
      });

      gsap.utils.toArray<HTMLElement>("[data-parallax]").forEach((el) => {
        const speed = Number(el.dataset.parallax || 0);
        if (!speed) return;
        gsap.fromTo(
          el,
          { y: -speed * 0.45 },
          {
            y: speed,
            ease: "none",
            scrollTrigger: {
              trigger: el.closest(".portal-section") ?? el,
              start: "top bottom",
              end: "bottom top",
              scrub: 0.55,
            },
          },
        );
      });

      // 背景大图：两层同图不同速（远层 96 / 近层 34），滚动时相对错动。
      // 位移只有幅值的 0.35 倍 —— .decor-layer 的 inset 是 -6%，
      // 超出这个余量就会在区块边缘露出插画的直边。
      gsap.utils.toArray<HTMLElement>("[data-decor]").forEach((el) => {
        const amt = Number(el.dataset.decor || 0) * 0.35;
        gsap.fromTo(
          el,
          { y: -amt },
          {
            y: amt,
            ease: "none",
            scrollTrigger: {
              trigger: el.closest(".portal-band") ?? el,
              start: "top bottom",
              end: "bottom top",
              scrub: 0.8,
            },
          },
        );
      });
    }, pageRef);

    const raf = requestAnimationFrame(() => ScrollTrigger.refresh());
    // 保底：入场动画依赖 ScrollTrigger，任何边缘情况（字体晚到、深链跳转、
    // 系统省电模式暂停 rAF）都可能让元素停在 opacity:0。营销页可以没有动画，
    // 但绝不能没有内容 —— 3 秒后把仍然隐形的 .portal-reveal 强制显示。
    const safety = window.setTimeout(() => {
      gsap.utils.toArray<HTMLElement>(".portal-reveal").forEach((el) => {
        if (Number(getComputedStyle(el).opacity) < 0.1) {
          gsap.set(el, { opacity: 1, y: 0 });
        }
      });
    }, 3000);
    return () => {
      cancelAnimationFrame(raf);
      window.clearTimeout(safety);
      ctx.revert();
    };
  }, [reducedMotion]);

  // 当前章节：rAF 节流的滚动观察（参考实现同款算法）
  useEffect(() => {
    let frame = 0;
    let last = -1;
    const update = () => {
      frame = 0;
      const vh = Math.max(1, window.innerHeight);
      const tops = PORTAL_CHAPTERS.map(
        (c) => sectionRefs.current[c.id]?.getBoundingClientRect().top ?? Number.POSITIVE_INFINITY,
      );
      const next = tops.reduce((acc, top, i) => (top <= vh * 0.42 ? i : acc), 0);
      if (next !== last) {
        last = next;
        setActiveChapter(next);
      }
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  const setSectionRef = useCallback(
    (id: PortalChapterId) => (el: HTMLElement | null) => {
      sectionRefs.current[id] = el;
    },
    [],
  );

  return (
    <main ref={pageRef} className="portal-page">
      <PortalNav
        activeChapter={activeChapter}
        onChapterClick={scrollToChapter}
        authenticated={authenticated}
      />
      <ChapterRail activeChapter={activeChapter} onChapterClick={scrollToChapter} />

      {/* 每个区分两层：
          .portal-band  —— 通铺整个视口宽度的底色层（data-band 决定深浅与过渡）；
          .portal-section —— max-width:1080px 的居中内容栏。
          底色绝对不能写在 .portal-section 上：它只有 1080px 宽，
          宽屏下会变成"中间一块深色、两边纸白"的硬切。 */}
      <div className="portal-content">
        {/* 背景大图挂在 .portal-band 上而不是 .portal-section 上：
            band 是通铺全宽的，插画才能像 bamborder 的竹子那样出血到屏幕外；
            放在 1080px 内容栏里会被裁成"中间一块线稿"。 */}
        <div className="portal-band" data-band="hero" ref={setSectionRef("hero")}>
          <DecorStage className="decor-stage--hero" blend="screen">
            <ChartRise />
          </DecorStage>
          <HeroSection
            authenticated={authenticated}
            onExplore={() => scrollToChapter(1)}
          />
        </div>
        <div className="portal-band" data-band="features" ref={setSectionRef("features")}>
          <DecorStage className="decor-stage--features" blend="multiply">
            <ChartRise />
          </DecorStage>
          <FeaturesSection />
        </div>
        <div className="portal-band" data-band="product" ref={setSectionRef("product")}>
          <DecorStage className="decor-stage--product" blend="multiply">
            <LedgerPage />
          </DecorStage>
          <ProductSection />
        </div>
        <div className="portal-band" data-band="journey" ref={setSectionRef("journey")}>
          <JourneySection />
        </div>
        <div className="portal-band" data-band="showcase" ref={setSectionRef("showcase")}>
          <DecorStage className="decor-stage--showcase" blend="multiply">
            <TierSteps />
          </DecorStage>
          <ShowcaseSection />
        </div>
        <div className="portal-band" data-band="boundary" ref={setSectionRef("boundary")}>
          <DecorStage className="decor-stage--boundary" blend="screen">
            <ChartRise />
          </DecorStage>
          <BoundarySection />
        </div>
      </div>

      <PortalFooter authenticated={authenticated} />
    </main>
  );
}
