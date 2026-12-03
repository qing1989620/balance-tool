import { useCountUp, useSpringNumber } from "./useCountUp";

/**
 * 数字滚动。缓动用于金额（稳稳落定），弹簧用于分数（略微过冲）。
 */
export function AnimatedNumber({
  value,
  format,
  mode = "ease",
  duration = 900,
}: {
  value: number;
  format?: (n: number) => string;
  mode?: "ease" | "spring";
  duration?: number;
}) {
  const eased = useCountUp(value, { duration, ease: "outQuint" });
  const sprung = useSpringNumber(value);
  const v = mode === "spring" ? sprung : eased;
  return <>{format ? format(v) : Math.round(v).toLocaleString("zh-CN")}</>;
}
