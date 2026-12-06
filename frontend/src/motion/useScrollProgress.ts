import { useEffect, useRef, useState } from "react";

/**
 * 跟踪元素在视口中的滚动进度：0 表示刚从底部进入，1 表示完全离开顶部。
 * 用 rAF 节流，只读 getBoundingClientRect，不触发额外布局。
 */
export function useScrollProgress<T extends HTMLElement = HTMLDivElement>() {
  const ref = useRef<T>(null);
  const [progress, setProgress] = useState(0);
  const frame = useRef(0);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    const compute = () => {
      frame.current = 0;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 1;
      const total = rect.height + vh;
      const passed = vh - rect.top;
      const p = total > 0 ? Math.min(1, Math.max(0, passed / total)) : 0;
      setProgress(p);
    };

    const onScroll = () => {
      if (frame.current) return;
      frame.current = requestAnimationFrame(compute);
    };

    compute();
    // 手机端官网的实际滚动容器是 body；桌面某些布局也可能是 body。
    // 只听 window.scroll 会漏掉 body 滚动事件，滚动叙事在手机上就“看起来没动”。
    const scrollers = [document.scrollingElement, document.body].filter(Boolean) as HTMLElement[];
    scrollers.forEach((scroller) => scroller.addEventListener("scroll", onScroll, { passive: true }));
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      scrollers.forEach((scroller) => scroller.removeEventListener("scroll", onScroll));
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame.current) cancelAnimationFrame(frame.current);
    };
  }, []);

  return { ref, progress };
}

/** 页面整体滚动进度，用于顶部进度条。 */
export function usePageScroll(): number {
  const [p, setP] = useState(0);
  useEffect(() => {
    let raf = 0;
    const compute = () => {
      raf = 0;
      const body = document.body;
      const de = document.documentElement;
      const scroller = body.scrollHeight > body.clientHeight ? body : (document.scrollingElement ?? de);
      const max = scroller.scrollHeight - window.innerHeight;
      setP(max > 0 ? Math.min(1, Math.max(0, scroller.scrollTop / max)) : 0);
    };
    const onScroll = () => {
      if (raf) return;
      raf = requestAnimationFrame(compute);
    };
    compute();
    const scrollers = [document.scrollingElement, document.body].filter(Boolean) as HTMLElement[];
    scrollers.forEach((scroller) => scroller.addEventListener("scroll", onScroll, { passive: true }));
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      scrollers.forEach((scroller) => scroller.removeEventListener("scroll", onScroll));
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);
  return p;
}
