import { useId, cloneElement, type ReactElement, type ReactNode } from "react";

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactElement<{ id?: string; "aria-describedby"?: string }>;
}) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {cloneElement(children, { id, "aria-describedby": hint ? id + "-hint" : undefined })}
      {hint ? <span id={id + "-hint"} className="hint">{hint}</span> : null}
    </div>
  );
}

export function Metric({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  tone?: "good" | "bad" | "warn";
}) {
  const color = tone === "good" ? "var(--good)" : tone === "bad" ? "var(--bad)" : tone === "warn" ? "var(--warn)" : undefined;
  return (
    <div className="metric">
      <span className="metric-label">{label}</span>
      <span className="metric-value" style={{ color }}>
        {value}
      </span>
      {sub ? <span className="metric-sub">{sub}</span> : null}
    </div>
  );
}

export function yuan(n: number): string {
  return n.toLocaleString("zh-CN", { maximumFractionDigits: 0 });
}

export function wan(n: number): string {
  if (Math.abs(n) >= 10000) return `${(n / 10000).toFixed(1)} 万`;
  return `${n.toFixed(0)} 元`;
}
