import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "./useInView";
import { usePageScroll, useScrollProgress } from "./useScrollProgress";
import { isStillMode } from "./useCountUp";

/** 视差：元素随滚动做反向位移，制造层次。 */
export function Parallax({
  children,
  range = 60,
  className = "",
}: {
  children: ReactNode;
  range?: number;
  className?: string;
}) {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const reduced = useReducedMotion();
  const offset = reduced ? 0 : (progress - 0.5) * range * 2;

  return (
    <div ref={ref} className={className}>
      <div style={{ transform: `translate3d(0, ${offset}px, 0)`, willChange: "transform" }}>{children}</div>
    </div>
  );
}

/** 滚动缩放：进入时从 0.94 推到 1，离开时轻微回落。 */
export function ScrollZoom({
  children,
  className = "",
  min = 0.94,
}: {
  children: ReactNode;
  className?: string;
  min?: number;
}) {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const reduced = useReducedMotion();
  const local = Math.min(1, Math.max(0, (progress - 0.1) / 0.5));
  const scale = reduced ? 1 : min + (1 - min) * local;

  return (
    <div ref={ref} className={className} style={{ transform: `scale(${scale})`, transformOrigin: "center top", transition: "transform .12s linear" }}>
      {children}
    </div>
  );
}

/** 顶部页面滚动进度条。 */
export function ScrollProgressBar() {
  const p = usePageScroll();
  return (
    <div className="scroll-progress" aria-hidden>
      <div className="scroll-progress-fill" style={{ transform: `scaleX(${p})` }} />
    </div>
  );
}

export interface StoryStep {
  title: string;
  body: string;
  tag?: string;
}

/**
 * 固定式滚动叙事：左侧文字滚动，右侧画面固定。
 * 外层拉高到 steps × 90vh，内部 sticky，滚动进度决定当前步骤。
 */
export function StickyStory({ steps }: { steps: StoryStep[] }) {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const reduced = useReducedMotion();
  const n = steps.length;
  const raw = progress * n;
  const active = Math.min(n - 1, Math.max(0, Math.floor(raw)));
  const local = Math.min(1, Math.max(0, raw - active));

  return (
    <div ref={ref} className="story" style={{ height: `${n * 88}vh` }}>
      <div className="story-sticky">
        <div className="story-left">
          {steps.map((s, i) => (
            <div key={i} className={`story-step${i === active ? " active" : ""}${i < active ? " done" : ""}`}>
              <span className="story-index">{String(i + 1).padStart(2, "0")}</span>
              <div>
                <div className="story-title">{s.title}</div>
                <div className="story-body">{s.body}</div>
              </div>
            </div>
          ))}
        </div>

        <div className="story-right">
          <div
            className="story-visual"
            style={{
              ["--story-progress" as string]: reduced ? 1 : local,
              ["--story-index" as string]: active,
            }}
          >
            <div className="story-orbit orbit-1" />
            <div className="story-orbit orbit-2" />
            <div className="story-core">
              <span className="story-core-value">
                {Math.round(((active + local) / n) * 100)}
              </span>
              <span className="story-core-label">推演进度</span>
            </div>
            <div className="story-node node-a" data-on={active >= 0}>信用</div>
            <div className="story-node node-b" data-on={active >= 1}>退税</div>
            <div className="story-node node-c" data-on={active >= 2}>现金流</div>
          </div>
        </div>
      </div>
    </div>
  );
}

const FRAMES = 28;

/**
 * 图片序列：预渲染 28 帧到离屏 canvas，滚动时按进度取帧绘制。
 * 帧内容是"政策规则网格逐格点亮"，用来表现规则库被逐条结构化的过程。
 */
export function ImageSequence({ className = "" }: { className?: string }) {
  const { ref, progress } = useScrollProgress<HTMLDivElement>();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frames = useRef<HTMLCanvasElement[]>([]);
  const reduced = useReducedMotion();
  const [frameIndex, setFrameIndex] = useState(FRAMES - 1);

  useEffect(() => {
    const cols = 7;
    const rows = 5;
    const w = 560;
    const h = 360;
    const built: HTMLCanvasElement[] = [];

    for (let f = 0; f < FRAMES; f++) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      if (!ctx) continue;

      ctx.fillStyle = "#0d1626";
      ctx.fillRect(0, 0, w, h);

      const t = f / (FRAMES - 1);
      const cells = cols * rows;
      const lit = Math.floor(cells * t);

      for (let i = 0; i < cells; i++) {
        const cx = 40 + (i % cols) * 72;
        const cy = 40 + Math.floor(i / cols) * 62;
        const on = i < lit;
        ctx.strokeStyle = on ? "rgba(77,125,255,.85)" : "rgba(120,140,175,.22)";
        ctx.fillStyle = on ? "rgba(47,107,255,.20)" : "rgba(255,255,255,.015)";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.roundRect(cx, cy, 56, 44, 6);
        ctx.fill();
        ctx.stroke();
        if (on) {
          ctx.fillStyle = "rgba(150,190,255,.9)";
          ctx.fillRect(cx + 10, cy + 12, 26, 3);
          ctx.fillRect(cx + 10, cy + 22, 34, 3);
        }
      }

      // 进度条
      ctx.fillStyle = "rgba(255,255,255,.08)";
      ctx.fillRect(40, h - 34, w - 80, 3);
      ctx.fillStyle = "#4d7dff";
      ctx.fillRect(40, h - 34, (w - 80) * t, 3);

      built.push(c);
    }
    frames.current = built;
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const idx =
      reduced || isStillMode()
        ? FRAMES - 1
        : Math.min(FRAMES - 1, Math.max(0, Math.round(progress * (FRAMES - 1))));
    setFrameIndex(idx);
    const frame = frames.current[idx];
    if (frame) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(frame, 0, 0, canvas.width, canvas.height);
    }
  }, [progress, reduced]);

  return (
    <div ref={ref} className={className}>
      <canvas ref={canvasRef} width={560} height={360} className="img-seq" />
      <div className="img-seq-caption">
        帧序列渲染 · 第 {frameIndex + 1} / {FRAMES} 帧
      </div>
    </div>
  );
}

/** 跑马灯：无限横向循环。 */
export function Marquee({
  items,
  speed = 26,
  className = "",
}: {
  items: string[];
  speed?: number;
  className?: string;
}) {
  const loop = [...items, ...items];
  return (
    <div className={`marquee ${className}`.trim()} style={{ ["--marquee-duration" as string]: `${speed}s` }}>
      <div className="marquee-track">
        {loop.map((item, i) => (
          <span className="marquee-item" key={i}>
            {item}
            <span className="marquee-sep" aria-hidden>·</span>
          </span>
        ))}
      </div>
    </div>
  );
}

/** 横向滚动：滚轮转横向 + 拖拽，用于政策卡片。 */
export function HorizontalScroll({ children, className = "" }: { children: ReactNode; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const drag = useRef({ down: false, startX: 0, scroll: 0 });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return;
      const max = el.scrollWidth - el.clientWidth;
      if (max <= 0) return;
      const next = el.scrollLeft + e.deltaY;
      // 只在容器内部还能移动时接管滚轮，到边界立刻放行，避免"滚不动页面"
      if (next < 0 || next > max) return;
      e.preventDefault();
      // 必须截断冒泡：Lenis 的 wheel 监听挂在根元素上，
      // 不截断的话它会把同一次滚轮当成页面滚动，卡片和页面一起动。
      e.stopPropagation();
      el.scrollLeft = next;
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  return (
    <div
      ref={ref}
      // Lenis 的原生豁免标记（双保险：上面已经 stopPropagation）
      data-lenis-prevent=""
      className={`hscroll ${className}`.trim()}
      onDragStart={(e) => e.preventDefault()}
      onPointerDown={(e) => {
        const el = ref.current;
        // 触屏交给浏览器原生横向滑动：pointer 拖拽会和系统手势抢滚动，
        // 表现为“滑动又卡又乱跳”。桌面鼠标没有原生横滑，仍走拖拽。
        if (e.pointerType !== "mouse") return;
        if (!el) return;
        drag.current = { down: true, startX: e.clientX, scroll: el.scrollLeft };
        // 指针可能在捕获前就被释放（快速点击 / 合成事件），此时会抛 NotFoundError；
        // 捕获只是为了让拖出容器后仍能收到 move，失败也不影响拖拽本身。
        try {
          el.setPointerCapture(e.pointerId);
        } catch {
          /* ignore */
        }
      }}
      onPointerMove={(e) => {
        const el = ref.current;
        if (!el || !drag.current.down) return;
        const max = el.scrollWidth - el.clientWidth;
        const next = drag.current.scroll - (e.clientX - drag.current.startX);
        el.scrollLeft = Math.min(max, Math.max(0, next));
      }}
      onPointerUp={(e) => {
        drag.current.down = false;
        const el = ref.current;
        if (el?.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
      }}
      onPointerCancel={(e) => {
        drag.current.down = false;
        const el = ref.current;
        if (el?.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
      }}
    >
      {children}
    </div>
  );
}
