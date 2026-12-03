import type { ReactNode } from "react";
import { useInView } from "./useInView";

/**
 * 交错出现：给子元素按顺序加延迟。
 * 用 CSS nth-child 控制，避免给每个子元素包一层额外 DOM。
 */
export function Stagger({
  children,
  step = 70,
  variant = "fade-up",
  className = "",
  once = true,
}: {
  children: ReactNode;
  step?: number;
  variant?: "fade-up" | "fade" | "scale" | "blur";
  className?: string;
  once?: boolean;
}) {
  const { ref, inView } = useInView<HTMLDivElement>({ threshold: 0.08, once });

  return (
    <div
      ref={ref}
      className={`stagger stagger-${variant}${inView ? " is-in" : ""} ${className}`.trim()}
      style={{ ["--stagger-step" as string]: `${step}ms` }}
    >
      {children}
    </div>
  );
}
