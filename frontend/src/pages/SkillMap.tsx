import { useRef, useState } from "react";
import {
  BookOpenText,
  CalendarDays,
  ClipboardCheck,
  ChartNoAxesColumn,
  History,
  BadgeCheck,
  Clock3,
  Building2,
  Calculator,
  GitBranch,
  ShieldCheck,
  X,
  Workflow,
  Check,
  ChevronRight,
} from "lucide-react";
import type { CaseSchema, FiscalFlow } from "../types";
import "./skillmap.css";

const details: Record<string, [string, string, typeof Workflow]> = {
  policy: [
    "政策依据",
    "从本地规则库定位与问题有关的政策文件，日报信息仅供参考。",
    BookOpenText,
  ],
  version: [
    "生效时间",
    "以申请日或模拟日为准，核对规则版本及其生效范围。",
    CalendarDays,
  ],
  facts: [
    "核对资料",
    "等待经办人确认企业资料。没有提供的字段不会按零计算。",
    ClipboardCheck,
  ],
  credit: [
    "信用评分",
    "按起评档次、扣分事项和限制条件模拟评价结果。",
    ChartNoAxesColumn,
  ],
  repair: ["修复模拟", "按选定的扣分事项和纠正天数模拟可恢复的分值。", History],
  grade: [
    "实际级别",
    "取提交申请时已生效的信用级别，修复预测单列。",
    BadgeCheck,
  ],
  window: [
    "资格核验",
    "检查一般纳税人身份、信用条件、处罚及优惠记录。",
    Clock3,
  ],
  tier: ["行业基期", "区分期末留抵和相对指定基期的新增留抵。", Building2],
  amount: ["退税测算", "按行业选取基数，分档后乘以进项构成比例。", Calculator],
  paths: [
    "路径比较",
    "核对三条申请路径的修复支出、等待成本及净现金流。",
    GitBranch,
  ],
  audit: [
    "独立核对",
    "对照本地引文，或用另一条计算路径核对金额和评分。",
    ShieldCheck,
  ],
};
const layout: Record<string, [number, number]> = {
  policy: [0, 0],
  version: [1, 0],
  facts: [2, 0],
  credit: [0, 1],
  repair: [0, 2],
  grade: [1, 1],
  window: [1, 2],
  tier: [2, 1],
  amount: [2, 2],
  paths: [0, 3],
  audit: [2, 3],
};
const stateName: Record<string, string> = {
  pass: "已完成",
  unknown: "待确认",
  fail: "已暂停",
  waiting: "待执行",
  unused: "未调用",
  ready: "可用",
};
export function NetworkView({
  schema,
  flow,
}: {
  schema: CaseSchema;
  flow?: FiscalFlow;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [selected, setSelected] = useState("policy");
  const [full, overview] = useState(!flow);
  const lookup = (id: string) => flow?.steps.find((s) => s.id === id);
  const state = (id: string) =>
    lookup(id)?.state ?? (flow ? "unused" : "ready");
  const open = () => {
    overview(!flow);
    setSelected(
      flow?.steps.find((s) => ["fail", "unknown"].includes(s.state))?.id ??
        flow?.steps.at(-1)?.id ??
        "facts",
    );
    dialog.current?.showModal();
  };
  const data = full ? schema.nodes : (flow?.steps ?? []);
  const pick = data.find((n) => n.id === selected) ?? data[0];
  if (!pick) return null;
  const [label, desc, Icon] = details[pick.id];
  const all = full ? data.map((n) => n.id) : [];
  const stages = flow?.steps ?? [];
  const total = stages.filter((n) => n.state === "pass").length;
  const edges = data.flatMap((n) => n.after.map((a) => [a, n.id]));
  const attach = full ? [...edges, ["paths", "audit"]] : edges;
  const color = (id: string) =>
    state(id) === "pass"
      ? "#248471"
      : state(id) === "fail"
        ? "#b94632"
        : state(id) === "unknown"
          ? "#b27014"
          : "#9eacc0";
  function route(a: string, b: string) {
    const [x, y] = layout[a],
      [u, v] = layout[b];
    const cx = x * 220 + 103,
      cy = y * 116 + 55,
      ex = u * 220 + 103,
      ey = v * 116 + 55;
    if (y === v) {
      if (a === "window" && b === "amount") return "M 407 287 H 459";
      return "M " + (cx + 84) + " " + cy + " H " + (ex - 84);
    }
    if (a === "facts" && b !== "tier")
      return (
        "M 543 87 V 103 Q 543 113 533 113 H " +
        (ex + 10) +
        " Q " +
        ex +
        " 113 " +
        ex +
        " 123 V " +
        (ey - 32)
      );
    if (a === "amount" && b === "paths")
      return "M 543 319 V 335 Q 543 345 533 345 H 113 Q 103 345 103 355 V 371";
    return "M " + cx + " " + (cy + 32) + " V " + (ey - 32);
  }
  return (
    <>
      <button className="sm-open" onClick={open} type="button">
        <Workflow size={17} />
        能力图谱
      </button>
      <dialog
        className="sm"
        ref={dialog}
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close();
        }}
      >
        <section>
          <header>
            <div>
              <Workflow size={21} />
              <strong>财税能力图谱</strong>
            </div>
            <button
              type="button"
              onClick={() => dialog.current?.close()}
              aria-label="关闭图谱"
            >
              <X size={20} />
            </button>
          </header>
          <div className="sm-bar">
            <div>
              <button
                disabled={!flow}
                className={!full ? "chosen" : ""}
                onClick={() => {
                  overview(false);
                  setSelected(stages[0].id);
                }}
              >
                本轮执行
              </button>
              <button
                className={full ? "chosen" : ""}
                onClick={() => overview(true)}
              >
                全部能力
              </button>
            </div>
            <span>
              {full
                ? "11 项专业能力"
                : total + " / " + stages.length + " 步完成"}
            </span>
          </div>
          <div className="sm-body">
            <div className="sm-canvas">
              {full ? (
                <div className="sm-chart">
                  <svg
                    viewBox="0 0 646 458"
                    role="img"
                    aria-label="按依赖关系连接的能力节点"
                  >
                    {attach.map(([a, b]) => (
                      <path
                        key={a + b}
                        d={route(a, b)}
                        fill="none"
                        stroke={
                          b === pick.id
                            ? "#116752"
                            : a === pick.id
                              ? "#629d8a"
                              : "#bfcfce"
                        }
                        strokeDasharray={b === "audit" ? "4 4" : undefined}
                        strokeWidth={b === pick.id ? 2.5 : 1.5}
                      />
                    ))}
                  </svg>
                  {all.map((id) => {
                    const [x, y] = layout[id],
                      [title, , Sym] = details[id];
                    return (
                      <button
                        key={id}
                        type="button"
                        className={pick.id === id ? "sel" : ""}
                        onClick={() => setSelected(id)}
                        style={{
                          left: (x * 220 + 103) / 6.46 + "%",
                          top: (y * 116 + 55) / 4.58 + "%",
                        }}
                      >
                        <Sym size={18} />
                        <span>{title}</span>
                        <i style={{ background: color(id) }} />
                      </button>
                    );
                  })}
                  <span className="sm-guide">按任务选择步骤</span>
                </div>
              ) : (
                <div className="sm-list">
                  {stages.map((n, i) => {
                    const Sym = details[n.id][2];
                    return (
                      <button
                        key={n.id}
                        className={pick.id === n.id ? "sel" : ""}
                        onClick={() => setSelected(n.id)}
                      >
                        <span className="sm-number">
                          {String(i + 1).padStart(2, "0")}
                        </span>
                        <Sym size={17} />
                        <strong>{n.name}</strong>
                        <small style={{ color: color(n.id) }}>
                          {n.state === "pass" && <Check size={14} />}
                          {stateName[n.state]}
                        </small>
                        <ChevronRight size={15} />
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
            <aside key={pick.id}>
              <div className="sm-icon">
                <Icon size={25} />
              </div>
              <span className="sm-badge" style={{ color: color(pick.id) }}>
                {stateName[state(pick.id)]}
              </span>
              <h3>{label}</h3>
              <p>{desc}</p>
              <h4>所需步骤</h4>
              <div>
                {pick.after.length
                  ? pick.after.map((id) => (
                      <button
                        className="sm-link"
                        key={id}
                        onClick={() => setSelected(id)}
                      >
                        {details[id][0]} <ChevronRight size={13} />
                      </button>
                    ))
                  : pick.id === "audit"
                    ? "依本轮任务决定"
                    : "直接从问题开始"}
              </div>
              <h4>本轮记录</h4>
              <p>
                {lookup(pick.id)?.detail ??
                  (state(pick.id) === "waiting"
                    ? "上一步尚未完成"
                    : flow
                      ? "本轮任务无需此步骤。"
                      : "完成一次提问后，可在这里查看实际记录。")}
              </p>
            </aside>
          </div>
        </section>
      </dialog>
    </>
  );
}
