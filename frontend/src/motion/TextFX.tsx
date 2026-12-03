import { useEffect, useState } from "react";
import { useInView } from "./useInView";
import { useScramble, useTypewriter } from "./useTypewriter";

/** 流光文字：渐变扫光，用于品牌名或强调标题。 */
export function ShimmerText({ children, className = "" }: { children: string; className?: string }) {
  return <span className={`shimmer ${className}`.trim()}>{children}</span>;
}

/** 打字机：带光标，进入视口后开始。 */
export function Typewriter({
  text,
  speed = 42,
  className = "",
  showCursor = true,
}: {
  text: string;
  speed?: number;
  className?: string;
  showCursor?: boolean;
}) {
  const { ref, inView } = useInView<HTMLSpanElement>({ threshold: 0.3 });
  const { shown, done } = useTypewriter(text, { speed, start: inView });

  return (
    <span ref={ref} className={`typewriter ${className}`.trim()}>
      {shown}
      {showCursor ? <span className={`caret${done ? " caret-idle" : ""}`} aria-hidden /> : null}
    </span>
  );
}

/** 乱码解码：用于状态提示、加载文案。 */
export function ScrambleText({
  text,
  className = "",
  speed = 30,
}: {
  text: string;
  className?: string;
  speed?: number;
}) {
  const { ref, inView } = useInView<HTMLSpanElement>({ threshold: 0.3 });
  const out = useScramble(text, { speed, start: inView });
  return (
    <span ref={ref} className={`scramble ${className}`.trim()}>
      {out}
    </span>
  );
}

const MORPH_WORDS = ["信用体检", "退税测算", "路径推演", "决策辅助"];

/**
 * 文字变形：同一位置轮换词语，逐字做交叉溶解。
 * 用于一句话里需要强调"它在做什么"的位置。
 */
export function MorphText({ words = MORPH_WORDS, interval = 2200 }: { words?: string[]; interval?: number }) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setIndex((i) => (i + 1) % words.length);
    }, interval);
    return () => window.clearInterval(timer);
  }, [words.length, interval]);

  const current = words[index];
  const next = words[(index + 1) % words.length];
  const width = Math.max(...words.map((w) => [...w].length));

  return (
    <span className="morph" style={{ ["--morph-ch" as string]: `${width}ch` }}>
      <span key={current} className="morph-word">
        {[...current].map((ch, i) => (
          <span key={i} className="morph-char" style={{ animationDelay: `${i * 26}ms` }}>
            {ch}
          </span>
        ))}
      </span>
      <span className="morph-ghost" aria-hidden>
        {next}
      </span>
    </span>
  );
}
