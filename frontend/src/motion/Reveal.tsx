import type { CSSProperties, ElementType, ReactNode } from "react";
import { useInView } from "./useInView";

export type RevealVariant =
  | "fade-up"
  | "fade"
  | "scale"
  | "blur"
  | "line"
  | "clip"
  | "mask";

export interface RevealProps {
  children: ReactNode;
  variant?: RevealVariant;
  delay?: number;
  duration?: number;
  as?: ElementType;
  className?: string;
  style?: CSSProperties;
  threshold?: number;
}

/**
 * 首屏/滚动入场。所有变体只动 transform、opacity、filter、clip-path，
 * 不触发布局重排。
 */
export function Reveal({
  children,
  variant = "fade-up",
  delay = 0,
  duration = 760,
  as: Tag = "div",
  className = "",
  style,
  threshold = 0.15,
}: RevealProps) {
  const { ref, inView } = useInView<HTMLDivElement>({ threshold });

  return (
    <Tag
      ref={ref}
      className={`rv rv-${variant}${inView ? " is-in" : ""} ${className}`.trim()}
      style={{
        transitionDelay: `${delay}ms`,
        transitionDuration: `${duration}ms`,
        ...style,
      }}
    >
      {children}
    </Tag>
  );
}
