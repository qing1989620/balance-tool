import { useEffect, useRef, useState } from "react";
import {
  Paperclip,
  Network,
  FileDown,
  ClipboardCheck,
  ChevronRight,
  Check,
  CircleHelp,
  ShieldAlert,
} from "lucide-react";
import { extractCase, errText } from "../api";
import type {
  CaseInputs,
  CaseSchema,
  FiscalFlow,
  Profile,
  TaxAnswer,
  FiscalMode,
} from "../types";
import "./fiscal.css";

export const modes: Record<FiscalMode, string> = {
  auto: "自动识别",
  policy: "政策解读",
  refund: "退税测算",
  credit: "信用评分",
  repair: "修复模拟",
  paths: "路径比较",
};
const status: CaseInputs = {
  pending: "待确认",
  verified: "核对完成",
  ineligible: "未满足条件",
  review: "请对照原文",
  quoted: "片段匹配",
  blocked: "暂停计算",
};
const note: CaseInputs = {
  start: "S1 信息齐全 · S2 仅常规记录 · S3 其他",
  ratio: "四行业及房地产自 2019 年 4 月起，其他行业按上期所属年度年初起算",
  window:
    "连续六月（按季为两季），房地产核对相对 2019 年 3 月末增量，其他行业核对期末余额。均须为正。",
  industry: "请核对销售额占比和经营期，混合业务请人工复核",
  grade: "模拟等级不能代替申请日的有效等级",
};
function fromProfile(p: Profile) {
  const out: CaseInputs = {
    industry: p.industry,
    years: String(p.established_years),
    start: p.start_score_tier,
    months: String(p.zero_declaration_months),
    reason: p.zero_declaration_reason,
    accounts: p.can_account_accurately ? "是" : "否",
    direct: p.has_direct_d ? "是" : "否",
    balance: String(p.excess_input_credit),
    ratio: String(Number((p.input_ratio * 100).toFixed(6))),
    cost: String(p.social_insurance_arrears),
    penalties: String(p.tax_penalty_times),
    fraud: p.has_fraud_record ? "是" : "否",
    prefer: p.enjoyed_immediate_refund ? "是" : "否",
  };
  for (const d of p.deductions)
    out[d.item_id] = String((+out[d.item_id] || 0) + d.months + d.times);
  return out;
}
function label(key: string, schema: CaseSchema, data: CaseInputs) {
  if (key === "base")
    return data.industry === "房地产开发经营业"
      ? "2019 年 3 月末留抵额"
      : "申请前一税款所属期上年末留抵额";
  return schema.fields[key]?.label ?? key;
}
function download(answer: TaxAnswer, schema: CaseSchema) {
  const f = answer.workflow!;
  const t = [
    "税无遗策  /  " + modes[f.route] + "  ·  " + status[f.status],
    answer.conclusion,
    "本次输入",
    ...Object.entries(f.values ?? {}).map(
      ([k, v]) =>
        label(k, schema, f.values ?? {}) +
        "  " +
        v +
        (schema.fields[k]?.unit ?? ""),
    ),
    "执行记录  /  " + f.version,
    ...f.steps.map((s) => s.name + "  " + (s.detail || "未执行")),
    "资料与版本",
    ...answer.basis.map((b) => [b.doc_no, b.clause, b.quote].join(" ")),
    ...(f.versions ?? []).map((v) =>
      [v.version, v.checksum, v.url, v.filing].join(" "),
    ),
    ...answer.caveats,
  ].join("\n\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\ufeff", t], { type: "text/plain;charset=utf-8" }),
  );
  a.download = "税无遗策-" + modes[f.route] + ".txt";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function NetworkView({
  schema,
  flow,
}: {
  schema: CaseSchema;
  flow?: FiscalFlow;
}) {
  const [selected, select] = useState("policy");
  const [angle, rotate] = useState(0);
  const [sphere, toggle] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const nodes = schema.nodes;
  const index = nodes.findIndex((n) => n.id === selected);
  const points = nodes.map((_, i) => {
    const a = (i * 2 * Math.PI) / nodes.length;
    if (!sphere) return [175 + 130 * Math.sin(a), 157 - 137 * Math.cos(a), 1];
    const y = (2 * (i + 0.5)) / nodes.length - 1,
      r = Math.sqrt(1 - y * y),
      lon = i * 2.4 + angle / 45;
    return [
      175 + 128 * r * Math.cos(lon),
      157 + 150 * y,
      0.84 + 0.16 * r * Math.sin(lon),
    ];
  });
  const current = flow?.steps.find((s) => s.id === selected);
  const deps = current?.after ?? nodes[index]?.after ?? [];
  return (
    <>
      <button
        type="button"
        className="fc-action"
        onClick={() => dialog.current?.showModal()}
      >
        <Network size={15} />
        能力图谱
      </button>
      <dialog ref={dialog} className="fc-dialog">
        <header>
          <strong>财税能力图谱</strong>
          <button onClick={() => dialog.current?.close()} aria-label="关闭图谱">
            ×
          </button>
        </header>
        <p>选择节点查看依赖。绿色表示最近一次问答中已通过的步骤。</p>
        <div className="fc-actions">
          <button className="fc-action" onClick={() => toggle(!sphere)}>
            {sphere ? "平面视图" : "球形视图"}
          </button>
          {sphere && (
            <input
              aria-label="旋转图谱"
              type="range"
              min="0"
              max="283"
              value={angle}
              onChange={(e) => rotate(+e.target.value)}
            />
          )}
        </div>
        <svg viewBox="0 0 350 315" aria-label="财税技能网络">
          {nodes.map((n, i) =>
            (flow?.steps.find((s) => s.id === n.id)?.after ?? n.after).map(
              (id) => {
                const j = nodes.findIndex((x) => x.id === id);
                return j < 0 ? null : (
                  <line
                    key={n.id + id}
                    x1={points[j][0]}
                    y1={points[j][1]}
                    x2={points[i][0]}
                    y2={points[i][1]}
                    stroke={n.id === selected ? "#13745f" : "#c6d7d3"}
                    strokeWidth={n.id === selected ? 2 : 1}
                  />
                );
              },
            ),
          )}
          {nodes.map((n, i) => (
            <g
              key={n.id}
              role="button"
              tabIndex={0}
              aria-label={n.name}
              onKeyDown={(e) => {
                if (e.key === "Enter") select(n.id);
              }}
              onClick={() => select(n.id)}
              transform={
                "translate(" +
                points[i].slice(0, 2).join(",") +
                ") scale(" +
                points[i][2] +
                ")"
              }
            >
              <rect
                x="-36"
                y="-13"
                width="72"
                height="26"
                rx="12"
                fill={
                  n.id === selected
                    ? "#135446"
                    : flow?.steps.some(
                          (s) => s.id === n.id && s.state === "pass",
                        )
                      ? "#baead8"
                      : "white"
                }
                stroke="#aad0c5"
              />
              <text
                textAnchor="middle"
                y="3.5"
                fontSize="9"
                fill={n.id === selected ? "white" : "#143c33"}
              >
                {n.name}
              </text>
            </g>
          ))}
        </svg>
        <strong>{nodes[index]?.name}</strong>
        <p>
          前置步骤　
          {deps.map((d) => nodes.find((x) => x.id === d)?.name).join("、") ||
            (selected === "audit" ? "按任务确定" : "无")}
        </p>
        <p>{current?.detail ?? (current ? "尚未执行" : "最近一轮未调用")}</p>
      </dialog>
    </>
  );
}

type Props = {
  latest: boolean;
  answer: TaxAnswer;
  schema: CaseSchema;
  profile?: Profile;
  busy: boolean;
  onRun: (route: FiscalMode, data: CaseInputs) => void;
};
export function FlowCard({
  latest,
  answer,
  schema,
  profile,
  busy,
  onRun,
}: Props) {
  const f = answer.workflow!;
  const [data, setData] = useState<CaseInputs>(f.values ?? {});
  const [notice, notify] = useState("");
  const [uploading, setUploading] = useState(false);
  const [reviewed, review] = useState(false);
  const keys = (f.fields ?? []).filter(
    (k) => !["base", "window", "reason"].includes(k),
  );
  if (["房地产开发经营业", "其他"].includes(data.industry))
    keys.push("base", "window");
  if (keys.includes("months") && data.months !== "0") keys.push("reason");
  const count = keys.filter((k) => data[k]?.trim()).length;
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    if (!latest && ref.current) ref.current.open = false;
  }, [latest]);
  const change = (updates: CaseInputs) => {
    review(false);
    setData((old) => {
      const v = { ...old };
      if (updates.industry && updates.industry !== old.industry) {
        delete v.base;
        delete v.window;
        delete v.ratio;
      }
      return { ...v, ...updates };
    });
  };
  async function parse(file: File) {
    setUploading(true);
    notify("");
    try {
      const extracted = await extractCase(file);
      const filtered = Object.fromEntries(
        Object.entries(extracted).filter(([k]) => keys.includes(k)),
      );
      change(filtered);
      notify(
        "匹配 " +
          Object.keys(filtered).length +
          " 项，已覆盖同名字段。请对照原件核实。",
      );
    } catch (e) {
      notify(errText(e));
    } finally {
      setUploading(false);
    }
  }
  return (
    <section className="fc-flow">
      {f.paths && (
        <div className="fc-compare">
          {f.paths.map((x) => (
            <div key={x.name}>
              <small>
                {x.name} · {x.grade} 级
              </small>
              <strong>
                {x.net === null
                  ? "未通过"
                  : Number(x.net).toLocaleString("zh-CN", {
                      minimumFractionDigits: 2,
                    }) + " 元"}
              </strong>
              <small>{x.net === null ? "核对资格" : "净现金流"}</small>
            </div>
          ))}
        </div>
      )}
      <details
        className="fc-trace"
        onToggle={(e) => {
          if (e.currentTarget.open)
            e.currentTarget.scrollIntoView({ block: "nearest" });
        }}
      >
        <summary>
          <span>
            {modes[f.route]} · {status[f.status]}
          </span>
          <span>
            {f.steps.filter((s) => s.state === "pass").length}/{f.steps.length}{" "}
            步 <ChevronRight size={14} />
          </span>
        </summary>
        {f.steps.map((s) => (
          <div key={s.id} data-state={s.state}>
            {s.state === "pass" ? (
              <Check size={15} />
            ) : s.state === "fail" ? (
              <ShieldAlert size={15} />
            ) : (
              <CircleHelp size={15} />
            )}
            <span>
              {s.name}
              <small>{s.detail ?? "等待上游完成"}</small>
            </span>
          </div>
        ))}
        {f.versions?.map((v) => (
          <p key={v.name}>
            <a href={v.url} target="_blank" rel="noreferrer">
              {v.name === "credit" ? "信用管理办法" : "留抵退税公告"}
            </a>
            　
            {v.filing && (
              <a href={v.filing} target="_blank" rel="noreferrer">
                征管公告
              </a>
            )}
            <small>
              {v.version} · {v.effective} 起 · {v.checksum.slice(0, 12)}
            </small>
          </p>
        ))}
      </details>
      {!!keys.length && (
        <details
          className="fc-form"
          ref={ref}
          open={latest && (f.status === "pending" || f.status === "blocked")}
        >
          <summary>
            <ClipboardCheck size={15} />
            核对本次资料　{count} / {keys.length}
          </summary>
          <div className="fc-actions">
            {profile && (
              <button
                type="button"
                className="fc-action"
                onClick={() => {
                  change(fromProfile(profile));
                  notify("已带入当前档案，含可能的默认值。请逐项核实。");
                }}
              >
                带入企业档案
              </button>
            )}
            <label className="fc-action">
              <Paperclip size={14} />
              {uploading ? "识别中…" : "识别材料"}
              <input
                type="file"
                hidden
                disabled={uploading}
                accept=".pdf,.docx,.pptx,.xlsx,.csv,.txt,.png,.webp,.jpg,.jpeg,.bmp"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void parse(file);
                  e.target.value = "";
                }}
              />
            </label>
            {keys.includes("D01") && (
              <button
                className="fc-action"
                onClick={() =>
                  change(
                    Object.fromEntries(
                      keys
                        .filter((k) => /^D\d/.test(k) && !data[k])
                        .map((k) => [k, "0"]),
                    ),
                  )
                }
              >
                其余扣分项均为 0
              </button>
            )}
          </div>
          <small>
            文档限 8 MB，PDF 读取前 12 页。图片调用平台 OCR
            服务。请先脱敏。文档在服务器提取字段，核对后随会话保存。
          </small>
          {notice && <p role="status">{notice}</p>}
          <div className="fc-fields">
            {keys.map((k) => {
              const spec = schema.fields[k];
              if (!spec) return null;
              const update = (v: string) => change({ [k]: v });
              return (
                <label key={k}>
                  <span>
                    {label(k, schema, data)} {spec.unit && " · " + spec.unit}
                  </span>
                  {spec.options.length ? (
                    <select
                      value={data[k] ?? ""}
                      onChange={(e) => update(e.target.value)}
                    >
                      <option value="">请选择</option>
                      {spec.options.map((o) => (
                        <option key={o} value={o}>
                          {schema.fields[o]?.label ?? o}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={k === "day" ? "date" : "number"}
                      min={k === "day" ? undefined : 0}
                      max={k === "day" ? undefined : spec.max}
                      step={spec.whole ? 1 : "any"}
                      value={data[k] ?? ""}
                      onChange={(e) => update(e.target.value)}
                      placeholder="待补充"
                    />
                  )}
                  {note[k] && <small>{note[k]}</small>}
                </label>
              );
            })}
          </div>
          <label className="fc-ack">
            <input
              type="checkbox"
              checked={reviewed}
              onChange={(e) => review(e.target.checked)}
            />
            已逐项核对，按本次资料模拟
          </label>
          <button
            className="fc-run"
            disabled={busy || uploading || count !== keys.length || !reviewed}
            onClick={() =>
              onRun(f.route, Object.fromEntries(keys.map((k) => [k, data[k]])))
            }
          >
            确认并测算
          </button>
        </details>
      )}
      <button
        className="fc-action"
        type="button"
        onClick={() => download(answer, schema)}
      >
        <FileDown size={14} />
        导出记录
      </button>
    </section>
  );
}
