import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "./useInView";

export type EaseName = "outCubic" | "outQuint" | "outExpo";

/** 静态模式：截图、打印、导出时跳过动画，直接呈现终值。 */
export function isStillMode(): boolean {
  return typeof document !== "undefined" && document.documentElement.classList.contains("motion-still");
}

const EASINGS: Record<EaseName, (t: number) => number> = {
  outCubic: (t) => 1 - Math.pow(1 - t, 3),
  outQuint: (t) => 1 - Math.pow(1 - t, 5),
  outExpo: (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
};

/** 缓动数字滚动：用于金额、分数等需要"落地感"的数值。 */
export function useCountUp(target: number, options: { duration?: number; ease?: EaseName; start?: boolean } = {}) {
  const { duration = 900, ease = "outQuint", start = true } = options;
  const [value, setValue] = useState(0);
  const reduced = useReducedMotion();

  useEffect(() => {
    if (!start) return;
    if (reduced || isStillMode()) {
      setValue(target);
      return;
    }
    let raf = 0;
    const t0 = performance.now();
    const from = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - t0) / duration);
      const eased = EASINGS[ease](t);
      setValue(from + (target - from) * eased);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration, ease, start, reduced]);

  return value;
}

/**
 * 弹簧数字：用真实弹簧积分（刚度/阻尼），适合"数字被推动"的手感。
 * 与缓动的区别是它会略微过冲再回稳。
 */
export function useSpringNumber(target: number, options: { stiffness?: number; damping?: number; start?: boolean } = {}) {
  const { stiffness = 120, damping = 18, start = true } = options;
  const [value, setValue] = useState(0);
  const state = useRef({ x: 0, v: 0 });
  const reduced = useReducedMotion();

  useEffect(() => {
    if (!start) return;
    if (reduced || isStillMode()) {
      setValue(target);
      return;
    }
    let raf = 0;
    let last = performance.now();

    const tick = (now: number) => {
      // 双向钳制：上限防掉帧大步长积分发散，下限防时钟回退（虚拟时间/休眠恢复）
      // 产生负 dt 让弹簧数值爆炸——真实浏览器不发生，但一旦发生数字会飞到几百。
      const dt = Math.min(0.032, Math.max(0, (now - last) / 1000));
      last = now;
      const s = state.current;
      const a = (target - s.x) * stiffness - s.v * damping;
      s.v += a * dt;
      s.x += s.v * dt;
      setValue(s.x);
      if (Math.abs(target - s.x) > 0.01 || Math.abs(s.v) > 0.01) {
        raf = requestAnimationFrame(tick);
      } else {
        s.x = target;
        s.v = 0;
        setValue(target);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, stiffness, damping, start, reduced]);

  return value;
}
