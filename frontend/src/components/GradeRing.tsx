import type { Grade } from "../types";

/** 等级配色对齐 zhishi-web 的功能色语义：绿=良好，蓝=可用，灰青=中性，橙=警示，红=阻断 */
const COLORS: Record<Grade, { main: string; soft: string }> = {
  A: { main: "#2f9469", soft: "#e8f6ef" },
  B: { main: "#3d82d6", soft: "#eaf2fd" },
  M: { main: "#7d9791", soft: "#eef3f1" },
  C: { main: "#d99a2b", soft: "#fdf3e2" },
  D: { main: "#dd5f5a", soft: "#fdeceb" },
};

export function GradeRing({ grade, score }: { grade: Grade; score: number }) {
  const c = COLORS[grade];
  const deg = Math.max(0, Math.min(100, score)) * 3.6;
  return (
    <div
      className="grade-ring"
      style={{
        background: `conic-gradient(${c.main} ${deg}deg, #eceae5 ${deg}deg)`,
      }}
    >
      <span style={{ color: c.main }}>{grade}</span>
    </div>
  );
}

export function gradeBadgeClass(grade: Grade): string {
  if (grade === "A") return "badge good";
  if (grade === "B") return "badge info";
  if (grade === "M") return "badge neutral";
  if (grade === "C") return "badge warn";
  return "badge bad";
}

export function gradeColor(grade: Grade): string {
  return COLORS[grade].main;
}
