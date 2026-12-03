import { useEffect, useState } from "react";
import { useReducedMotion } from "./useInView";

/** 打字机：逐字显示。 */
export function useTypewriter(text: string, options: { speed?: number; startDelay?: number; start?: boolean } = {}) {
  const { speed = 42, startDelay = 0, start = true } = options;
  const [shown, setShown] = useState("");
  const reduced = useReducedMotion();

  useEffect(() => {
    if (!start) return;
    if (reduced) {
      setShown(text);
      return;
    }
    setShown("");
    let i = 0;
    let timer = 0;
    const begin = window.setTimeout(() => {
      timer = window.setInterval(() => {
        i += 1;
        setShown(text.slice(0, i));
        if (i >= text.length) window.clearInterval(timer);
      }, speed);
    }, startDelay);
    return () => {
      window.clearTimeout(begin);
      window.clearInterval(timer);
    };
  }, [text, speed, startDelay, start, reduced]);

  return { shown, done: shown.length >= text.length };
}

const POOL = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#$%&*<>/\\|";

/**
 * 乱码解码：先显示随机字符，再逐位"落定"为目标字符。
 * seed 用于让同一段文本每次解码的节奏略有差异。
 */
export function useScramble(text: string, options: { speed?: number; start?: boolean } = {}) {
  const { speed = 34, start = true } = options;
  const [out, setOut] = useState(text);
  const reduced = useReducedMotion();

  useEffect(() => {
    if (!start) return;
    if (reduced) {
      setOut(text);
      return;
    }
    const chars = [...text];
    let revealed = 0;
    const timer = window.setInterval(() => {
      revealed += 1;
      const next = chars
        .map((ch, i) => {
          if (i < revealed || ch === " ") return ch;
          return POOL[Math.floor(Math.random() * POOL.length)];
        })
        .join("");
      setOut(next);
      if (revealed >= chars.length) {
        window.clearInterval(timer);
        setOut(text);
      }
    }, speed);
    return () => window.clearInterval(timer);
  }, [text, speed, start, reduced]);

  return out;
}
