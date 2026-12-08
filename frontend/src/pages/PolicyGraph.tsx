/**
 * 政策知识图谱。
 *
 * 结构固定为三层：政策原文 → 规则库 → 可享权益。政策数量是规则的数倍，
 * 所以不用力导向（每次刷新位置都变，讲给别人听时"上次那个点在哪"就找不到），
 * 改用按"归属域"分组的确定性泳道布局：
 *
 * 1. 四个规则库各占一条横向泳道，用域色区分；
 * 2. 政策按实际挂靠的规则库排进对应泳道，连线在泳道内水平出线，不会交叉成扇形；
 * 3. 没有挂靠任何规则库的政策单独成组并明确标注，不画推测性连线。
 *
 * 交互：悬停节点高亮它的完整路径（政策 → 规则库 → 权益），其余淡出。
 */
import { useEffect, useMemo, useState } from "react";
import { api, errText } from "../api";
import type { GraphNode, KnowledgeGraph } from "../types";
import { Reveal, SplitText } from "../motion";

/* 四个域的语义色：青绿(信用) / 砖红(退税) / 靛蓝(个税) / 琥珀(用工) */
const DOMAIN_COLORS = [
  "hsl(176 45% 36%)",
  "hsl(20 62% 44%)",
  "hsl(222 47% 48%)",
  "hsl(38 66% 40%)",
];

const COL = { right: 88, rule: 336, policy: 466 };
const CARD_W = 164;
const RULE_W = 184;
const PILL_W = 398;
const PILL_H = 24;
const GAP_IN = 7;
const GAP_GROUP = 32;
const TOP = 52;

const TYPE_LABEL: Record<string, string> = {
  policy: "政策原文",
  rule: "规则库",
  right: "可享权益",
};

const COVER_LABEL: Record<string, string> = {
  modelled: "已建模",
  rule_like_unmodelled: "规则型，尚未建模",
  narrative: "纲领/叙述型，无需建模",
};

export default function PolicyGraph() {
  const [data, setData] = useState<KnowledgeGraph | null>(null);
  const [error, setError] = useState("");
  const [audience, setAudience] = useState<"all" | "b" | "c">("all");
  const [active, setActive] = useState<GraphNode | null>(null);
  const [hot, setHot] = useState<string | null>(null);

  useEffect(() => {
    api
      .knowledgeGraph()
      .then(setData)
      .catch((e) => setError(errText(e)));
  }, []);

  /* ---------- 关系索引 ---------- */
  const rel = useMemo(() => {
    const policyToRule = new Map<string, string>();
    const ruleToRight = new Map<string, string>();
    const ruleToPolicies = new Map<string, string[]>();
    data?.edges.forEach((e) => {
      if (e.kind === "supports") {
        ruleToRight.set(e.source, e.target);
        return;
      }
      // 只有指向规则库的边才建立"挂靠"关系；政策间引用（cites）单独画弧
      if (!e.target.startsWith("rule-")) return;
      policyToRule.set(e.source, e.target);
      const arr = ruleToPolicies.get(e.target) ?? [];
      arr.push(e.source);
      ruleToPolicies.set(e.target, arr);
    });
    return { policyToRule, ruleToRight, ruleToPolicies };
  }, [data]);

  /* ---------- 分组泳道布局 ---------- */
  const layout = useMemo(() => {
    if (!data) return null;
    const rules = data.nodes.filter((n) => n.type === "rule");
    const rights = data.nodes.filter((n) => n.type === "right");
    const policies = data.nodes.filter((n) => n.type === "policy");

    const groups = rules.map((r, i) => ({
      rule: r,
      color: DOMAIN_COLORS[i % DOMAIN_COLORS.length],
      policies: policies
        .filter((p) => rel.policyToRule.get(p.id) === r.id)
        .sort((a, b) => a.title.localeCompare(b.title, "zh")),
      rights: rights.filter((rt) => rel.ruleToRight.get(r.id) === rt.id),
    }));

    const orphans = policies
      .filter((p) => !rel.policyToRule.has(p.id))
      .sort((a, b) => a.title.localeCompare(b.title, "zh"));

    const pos = new Map<string, { x: number; y: number }>();
    const bands: { y1: number; y2: number; color: string; ruleId: string }[] = [];
    let cursor = TOP;

    groups.forEach((g) => {
      const startY = cursor;
      g.policies.forEach((p) => {
        pos.set(p.id, { x: COL.policy, y: cursor });
        cursor += PILL_H + GAP_IN;
      });
      const endY = Math.max(cursor - GAP_IN, startY + PILL_H);
      const cy = (startY + endY) / 2;
      pos.set(g.rule.id, { x: COL.rule, y: cy });
      g.rights.forEach((rt) => pos.set(rt.id, { x: COL.right, y: cy }));
      bands.push({ y1: startY - 9, y2: endY + 9, color: g.color, ruleId: g.rule.id });
      cursor = endY + GAP_GROUP;
    });

    return { groups, orphans, pos, height: Math.max(cursor + 18, 200), bands };
  }, [data, rel]);

  /* ---------- 悬停高亮集合（只沿路径单向扩散，不点亮同组兄弟政策） ---------- */
  const hotSet = useMemo(() => {
    if (!hot || !data) return null;
    const s = new Set<string>([hot]);
    const node = data.nodes.find((n) => n.id === hot);
    if (!node) return s;
    if (node.type === "policy") {
      const rule = rel.policyToRule.get(hot);
      if (rule) {
        s.add(rule);
        const rt = rel.ruleToRight.get(rule);
        if (rt) s.add(rt);
      }
    } else if (node.type === "rule") {
      (rel.ruleToPolicies.get(hot) ?? []).forEach((p) => s.add(p));
      const rt = rel.ruleToRight.get(hot);
      if (rt) s.add(rt);
    } else {
      for (const [rule, rt] of rel.ruleToRight) {
        if (rt === hot) {
          s.add(rule);
          (rel.ruleToPolicies.get(rule) ?? []).forEach((p) => s.add(p));
        }
      }
    }
    return s;
  }, [hot, data, rel]);

  const cold = (id: string) => (hotSet ? !hotSet.has(id) : false);
  const dimByAudience = (n: GraphNode) =>
    audience !== "all" && n.type === "policy" && n.audience !== audience;

  const colorOf = (id: string): string => {
    let ruleId = rel.policyToRule.get(id);
    if (!ruleId && id.startsWith("rule")) ruleId = id;
    if (!ruleId && id.startsWith("right")) {
      for (const [r, rt] of rel.ruleToRight) if (rt === id) ruleId = r;
    }
    const idx = layout?.groups.findIndex((g) => g.rule.id === ruleId) ?? -1;
    return idx >= 0 ? DOMAIN_COLORS[idx % DOMAIN_COLORS.length] : "hsl(30 6% 62%)";
  };

  if (error) return <div className="callout bad">图谱加载失败：{error}</div>;
  if (!data || !layout) {
    return (
      <div className="card">
        <span className="loading">
          <span className="dot" />
          <span className="dot" />
          <span className="dot" />
          正在装配图谱
        </span>
      </div>
    );
  }

  const activeRule = active ? rel.policyToRule.get(active.id) : undefined;

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策知识图谱" step={56} />
        <Reveal variant="blur" delay={150} as="p">
          四套规则库各自成组，政策按真实建模关系挂在对应泳道下。连线只表示可核验的建模与引用关系，
          没有挂靠的政策不进入画布，只在右侧列出，不做推测性连线。
        </Reveal>
      </div>

      <div className="kg-toolbar">
        <div className="tl-seg">
          {(["all", "b", "c"] as const).map((k) => (
            <button
              key={k}
              className={`tl-seg-btn${audience === k ? " on" : ""}`}
              onClick={() => setAudience(k)}
            >
              {k === "all" ? "全部" : k === "b" ? "企业端" : "个人端"}
            </button>
          ))}
        </div>
        <div className="kg-stats">
          <span>政策 {data.stats.policies}</span>
          <span>规则库 {data.stats.rules}</span>
          <span>权益 {data.stats.rights}</span>
          <span className="kg-gap">未挂靠 {data.stats.rule_like_unmodelled}</span>
        </div>
      </div>

      <div className="kg-layout">
        <div className="card kg-canvas" onMouseLeave={() => setHot(null)}>
          <svg
            viewBox={`0 0 900 ${layout.height}`}
            className="kg-svg"
            role="img"
            aria-label="政策知识图谱"
          >
            {/* 列标题 */}
            <text x={COL.right} y={22} textAnchor="middle" className="kg-col-title">
              可享权益
            </text>
            <text x={COL.rule} y={22} textAnchor="middle" className="kg-col-title">
              规则库
            </text>
            <text x={COL.policy + 8} y={22} textAnchor="start" className="kg-col-title">
              政策原文
            </text>

            {/* 泳道底色 */}
            {layout.bands.map((b) => (
              <rect
                key={`band-${b.ruleId}`}
                x={COL.right - CARD_W / 2 - 18}
                y={b.y1}
                width={PILL_W + CARD_W + RULE_W + 76}
                height={b.y2 - b.y1}
                rx={14}
                fill={b.color}
                opacity={0.065}
              />
            ))}

            {/* 连线：先画，压在节点之下 */}
            {data.edges.map((e, i) => {
              const from = layout.pos.get(e.source);
              const to = layout.pos.get(e.target);
              if (!from || !to) return null;
              const faded = cold(e.source) || cold(e.target);
              const key = `${e.source}-${e.target}-${i}`;

              /* 政策 ↔ 政策：引用关系，右侧细弧，常态几乎不可见 */
              if (e.kind !== "supports" && !e.target.startsWith("rule-")) {
                const x1 = from.x + PILL_W;
                const x2 = to.x + PILL_W;
                const out = 34 + Math.abs(x1 - x2) * 0.2;
                const d = `M ${x1} ${from.y} C ${x1 + out} ${from.y}, ${x2 + out} ${to.y}, ${x2} ${to.y}`;
                return (
                  <path
                    key={key}
                    d={d}
                    fill="none"
                    stroke={colorOf(e.source)}
                    strokeWidth={1}
                    strokeDasharray="3 3"
                    opacity={faded ? 0.04 : hotSet ? 0.42 : 0.1}
                    className="kg-edge"
                  />
                );
              }

              /* 政策 → 规则库 / 规则库 → 权益：水平 C 曲线 */
              const isSupports = e.kind === "supports";
              const x1 = isSupports ? from.x - RULE_W / 2 : from.x;
              const x2 = isSupports ? to.x + CARD_W / 2 : to.x + RULE_W / 2;
              const dx = Math.max(34, Math.abs(x1 - x2) * 0.42);
              const d = `M ${x1} ${from.y} C ${x1 - dx} ${from.y}, ${x2 + dx} ${to.y}, ${x2} ${to.y}`;
              return (
                <path
                  key={key}
                  d={d}
                  fill="none"
                  stroke={colorOf(e.source)}
                  strokeWidth={hotSet && !faded ? 1.6 : 1}
                  opacity={faded ? 0.06 : hotSet ? 0.5 : 0.2}
                  strokeLinecap="round"
                  className="kg-edge"
                />
              );
            })}

            {/* 节点 */}
            {data.nodes.map((n) => {
              const p = layout.pos.get(n.id);
              if (!p) return null;
              const isCold = cold(n.id);
              const isDim = dimByAudience(n);
              const cls = `kg-node ${n.type}${isCold || isDim ? " dim" : ""}${
                active?.id === n.id ? " active" : ""
              }`;
              const color = colorOf(n.id);

              /* 政策：胶囊 */
              if (n.type === "policy") {
                const label = n.title.length > 30 ? `${n.title.slice(0, 30)}…` : n.title;
                return (
                  <g
                    key={n.id}
                    className={cls}
                    onMouseEnter={() => setHot(n.id)}
                    onClick={() => setActive(n)}
                  >
                    <rect
                      x={p.x}
                      y={p.y - PILL_H / 2}
                      width={PILL_W}
                      height={PILL_H}
                      rx={PILL_H / 2}
                      className="kg-pill"
                    />
                    <circle cx={p.x + 13} cy={p.y} r={3.4} fill={color} />
                    <text x={p.x + 24} y={p.y + 3.8} className="kg-label">
                      {label}
                    </text>
                    {n.coverage === "modelled" ? (
                      <text x={p.x + PILL_W - 11} y={p.y + 3.6} textAnchor="end" className="kg-chip on">
                        已建模
                      </text>
                    ) : n.coverage === "rule_like_unmodelled" ? (
                      <text x={p.x + PILL_W - 11} y={p.y + 3.6} textAnchor="end" className="kg-chip">
                        未建模
                      </text>
                    ) : null}
                  </g>
                );
              }

              /* 规则库 / 权益：卡片 */
              const isRule = n.type === "rule";
              const w = isRule ? RULE_W : CARD_W;
              const h = isRule ? 50 : 44;
              const count = isRule ? (rel.ruleToPolicies.get(n.id) ?? []).length : 0;
              return (
                <g
                  key={n.id}
                  className={cls}
                  onMouseEnter={() => setHot(n.id)}
                  onClick={() => setActive(n)}
                >
                  <rect
                    x={p.x - w / 2}
                    y={p.y - h / 2}
                    width={w}
                    height={h}
                    rx={12}
                    className="kg-card"
                  />
                  <rect
                    x={p.x - w / 2}
                    y={p.y - h / 2 + 9}
                    width={3}
                    height={h - 18}
                    rx={2}
                    fill={color}
                  />
                  <text x={p.x - w / 2 + 14} y={p.y - (isRule ? 4 : -5)} className="kg-card-title">
                    {n.title}
                  </text>
                  <text x={p.x - w / 2 + 14} y={p.y + 12} className="kg-sub">
                    {isRule ? `v${n.version ?? "—"} · ${count} 份政策` : "凭级可享"}
                  </text>
                </g>
              );
            })}

          </svg>

          <div className="kg-legend">
            {layout.groups.map((g) => (
              <span key={g.rule.id}>
                <i style={{ background: g.color }} />
                {g.rule.title}
              </span>
            ))}
            <span>
              <i className="lg-policy" />
              政策原文
            </span>
          </div>
        </div>

        <div className="kg-side">
          <div className="card">
            <div className="card-title">节点详情</div>
            {active ? (
              <div className="kg-detail">
                <span className={`tl-badge ${active.type === "policy" ? "active" : "local"}`}>
                  {TYPE_LABEL[active.type]}
                </span>
                <h3>{active.title}</h3>
                {active.type === "policy" ? (
                  <ul className="kg-kv">
                    <li>
                      <span>面向</span>
                      {active.audience === "b" ? "企业" : "个人"}
                    </li>
                    <li>
                      <span>字数</span>
                      {active.chars} 字
                    </li>
                    <li>
                      <span>建模状态</span>
                      {COVER_LABEL[active.coverage ?? "narrative"] ?? "—"}
                    </li>
                    <li>
                      <span>归属规则库</span>
                      {activeRule
                        ? data.nodes.find((x) => x.id === activeRule)?.title ?? "—"
                        : "未挂靠"}
                    </li>
                    <li>
                      <span>被引用</span>
                      {active.in_degree ?? 0} 次
                    </li>
                  </ul>
                ) : active.type === "rule" ? (
                  <ul className="kg-kv">
                    <li>
                      <span>版本</span>v{active.version ?? "—"}
                    </li>
                    <li>
                      <span>生效</span>
                      {active.effective_from || "—"}
                    </li>
                    <li>
                      <span>挂靠政策</span>
                      {(rel.ruleToPolicies.get(active.id) ?? []).length} 份
                    </li>
                  </ul>
                ) : (
                  <ul className="kg-kv">
                    <li>
                      <span>说明</span>
                      {active.desc ?? "—"}
                    </li>
                    <li>
                      <span>依据</span>
                      {active.clause ?? "—"}
                    </li>
                  </ul>
                )}
              </div>
            ) : (
              <p className="kg-empty">悬停节点高亮它的完整路径，点击查看细节。</p>
            )}
          </div>

          <div className="card">
            <div className="card-title">
              未挂靠任何规则库
              <small>{layout.orphans.length} 份</small>
            </div>
            <ul className="kg-gaps">
              {layout.orphans.map((g) => (
                <li key={g.id}>
                  <span className="mono">{g.id}</span>
                  {g.title}
                </li>
              ))}
            </ul>
            <p className="muted" style={{ fontSize: 11, lineHeight: 1.7, marginTop: 8 }}>
              这些政策本身是规则型（有量化条款），但业务含义需要人工确认后才能建模。
              图谱不给它们画线，避免看起来"已经支持"。
            </p>
          </div>
        </div>
      </div>
    </>
  );
}
