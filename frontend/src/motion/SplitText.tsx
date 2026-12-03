import type { CSSProperties } from "react";
import { useInView } from "./useInView";

/**
 * 按字符显现：中文逐字上浮，适合标题。
 * 空格用不含动画的占位 span，避免行内断行错乱。
 */
export function SplitText({
  text,
  className = "",
  step = 36,
  delay = 0,
  as: Tag = "span",
  style,
}: {
  text: string;
  className?: string;
  step?: number;
  delay?: number;
  as?: "span" | "h1" | "h2" | "h3" | "div";
  style?: CSSProperties;
}) {
  const { ref, inView } = useInView<HTMLDivElement>({ threshold: 0.2 });
  const chars = [...text];

  return (
    <Tag ref={ref as never} className={`split${inView ? " is-in" : ""} ${className}`.trim()} style={style}>
      {chars.map((ch, i) => {
        if (ch === " ") return <span key={i} className="split-space">&nbsp;</span>;
        return (
          <span key={i} className="split-char" style={{ transitionDelay: `${delay + i * step}ms` }}>
            {ch}
          </span>
        );
      })}
    </Tag>
  );
}
