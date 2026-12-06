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
  // 手机/平板走原生触屏滚动。Lenis 的 syncTouch:false 只是不做触屏平滑，
  // 但它仍会接管 wheel/scroll 状态；在触屏设备上会出现“滚动叙事不动”的假死。
  // 这里直接禁用 Lenis，让 ScrollTrigger 回归原生 scroll 事件。
  const [touchScroll] = useState(
    () => window.matchMedia("(hover: none), (pointer: coarse)").matches,
  );

  useEffect(() => {
    document.title = "税无遗策 — 把纳税信用规则，变成算得清的账";
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setReducedMotion(media.matches);
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  // 手机端官网的真实滚动容器是 body；取绝对 Y 要优先读 body.scrollTop。
  const getScroller = useCallback(() => {
    const body = document.body;
    return body.scrollHeight > body.clientHeight
      ? body
      : (document.scrollingElement ?? document.documentElement);
  }, []);

  const pageScrollTop = useCallback(
    () => getScroller().scrollTop,
    [getScroller],
  );

  const scrollToTargetY = useCallback(
    (targetY: number) => {
      if (lenisRef.current && !reducedMotion && !touchScroll) {
        lenisRef.current.scrollTo(targetY, { duration: 0.92 });
      } else {
        getScroller().scrollTo({ top: targetY, behavior: reducedMotion ? "auto" : "smooth" });
      }
    },
    [getScroller, reducedMotion, touchScroll],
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
      scrollToTargetY(el.getBoundingClientRect().top + pageScrollTop());
    },
    [pageScrollTop, scrollToTargetY],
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
      if (reducedMotion || touchScroll) {
        el.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "start" });
      } else {
        lenisRef.current?.scrollTo(el, { immediate: true });
        ScrollTrigger.refresh();
      }
    }, 120);
    return () => window.clearTimeout(timer);
  }, [reducedMotion, touchScroll]);

  // Lenis 平滑滚动：与参考实现同款参数（0.95s、指数缓出）
  useEffect(() => {
    if (reducedMotion || touchScroll) return;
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
  }, [reducedMotion, touchScroll]);

  // 统一动效：入场显现用 IntersectionObserver；视差用自研 scroll/rAF。
  // 原因：官网手机端的滚动容器是 body，GSAP ScrollTrigger 默认跟 window 走，
  // 会在触屏上漏掉滚动事件。IO + rAF 在 body / window 两种容器下都稳定。
  useEffect(() => {
    if (reducedMotion || !pageRef.current) return;
    const page = pageRef.current;
    const cleanups: Array<() => void> = [];

    const ctx = gsap.context(() => {
      // 入场显现：元素进入视口才播放，兼容 body 滚动。
      gsap.utils.toArray<HTMLElement>(".portal-reveal", page).forEach((el) => {
        gsap.set(el, { y: 26, opacity: 0 });
        const io = new IntersectionObserver(
          (entries) => {
            for (const entry of entries) {
              if (!entry.isIntersecting) continue;
              gsap.to(el, { y: 0, opacity: 1, duration: 0.72, ease: "power3.out" });
              io.disconnect();
              break;
            }
          },
          { rootMargin: "0px 0px -8% 0px", threshold: 0.08 },
        );
        io.observe(el);
        cleanups.push(() => io.disconnect());
      });

      // 视差：空心字 / 深度层 / 背景插画，统一按所在区块进度推进。
      const parallaxEls = gsap.utils.toArray<HTMLElement>(
        "[data-stroke-parallax], [data-parallax], [data-decor]",
        page,
      );
      const updateParallax = () => {
        frame = 0;
        const vh = Math.max(1, window.innerHeight);
        for (const el of parallaxEls) {
          const container =
            el.closest<HTMLElement>(".portal-section") ?? el.closest<HTMLElement>(".portal-band") ?? el;
          const rect = container.getBoundingClientRect();
          const progress = Math.min(1, Math.max(0, (vh - rect.top) / (rect.height + vh)));

          if (el.dataset.strokeParallax !== undefined) {
            const dir = Number(el.dataset.strokeParallax || 1);
            gsap.set(el, { xPercent: -4 * dir + 10 * dir * progress });
          } else if (el.dataset.parallax !== undefined) {
            const speed = Number(el.dataset.parallax || 0);
            if (speed) gsap.set(el, { y: -speed * 0.45 + speed * 1.45 * progress });
          } else if (el.dataset.decor !== undefined) {
            // 位移只有幅值的 0.35 倍：.decor-layer 的 inset:-6% 是余量。
            const amt = Number(el.dataset.decor || 0) * 0.35;
            gsap.set(el, { y: -amt + amt * 2 * progress });
          }
        }
      };
      let frame = 0;
      const onScroll = () => {
        if (frame) return;
        frame = requestAnimationFrame(updateParallax);
      };
      updateParallax();
      const scrollers = [document.scrollingElement, document.body].filter(Boolean) as HTMLElement[];
      scrollers.forEach((scroller) => scroller.addEventListener("scroll", onScroll, { passive: true }));
      window.addEventListener("resize", onScroll);
      cleanups.push(() => {
        scrollers.forEach((scroller) => scroller.removeEventListener("scroll", onScroll));
        window.removeEventListener("resize", onScroll);
        cancelAnimationFrame(frame);
      });
    }, pageRef);

    // 保底：字体晚到、系统省电暂停 rAF 等边缘情况可能让 reveal 停在透明态。
    // 营销页可以没有动画，但绝不能没有内容 —— 3 秒后强制显示。
    const safety = window.setTimeout(() => {
      gsap.utils.toArray<HTMLElement>(".portal-reveal", page).forEach((el) => {
        if (Number(getComputedStyle(el).opacity) < 0.1) {
          gsap.set(el, { opacity: 1, y: 0 });
        }
      });
    }, 3000);

    return () => {
      window.clearTimeout(safety);
      cleanups.forEach((cleanup) => cleanup());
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
    const scrollers = [document.scrollingElement, document.body].filter(Boolean) as HTMLElement[];
    scrollers.forEach((scroller) => scroller.addEventListener("scroll", onScroll, { passive: true }));
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(frame);
      scrollers.forEach((scroller) => scroller.removeEventListener("scroll", onScroll));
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
