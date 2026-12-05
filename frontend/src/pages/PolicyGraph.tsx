/**
 * 政策知识图谱。
 *
 * 三层：政策原文 → 规则库 → 可享权益。
 * 布局用确定性分列而不是力导向：政策只有几十个，力导向每次刷新位置都变，
 * 讲给别人听时"上次那个点在哪"就找不到了。
 *
 * 未建模的政策不画假线，而是列在右侧"未建模清单"里。
 */
import { useEffect, useMemo, useState } from "react";
import { api, errText } from "../api";
import type { GraphNode, KnowledgeGraph } from "../types";
import { Reveal, SplitText } from "../motion";

const COL_X = { right: 96, rule: 330, policy: 560 };
const ROW_H = 32;
const TOP = 40;

const TYPE_LABEL: Record<string, string> = {
  policy: "政策原文",
  rule: "规则库",
  right: "可享权益",
};

export default function PolicyGraph() {
  const [data, setData] = useState<KnowledgeGraph | null>(null);
  const [error, setError] = useState("");
  const [audience, setAudience] = useState<"all" | "b" | "c">("all");
  const [active, setActive] = useState<GraphNode | null>(null);

  useEffect(() => {
    api
      .knowledgeGraph()
      .then(setData)
      .catch((e) => setError(errText(e)));
  }, []);

  const layout = useMemo(() => {
    if (!data) return null;
    const order = { modelled: 0, rule_like_unmodelled: 1, narrative: 2 } as const;
    const policies = data.nodes
      .filter((n) => n.type === "policy")
      .sort((a, b) =>
        (order[a.coverage ?? "narrative"] - order[b.coverage ?? "narrative"]) ||
        (a.audience === b.audience ? 0 : a.audience === "b" ? -1 : 1)
      );
    const rules = data.nodes.filter((n) => n.type === "rule");
    const rights = data.nodes.filter((n) => n.type === "right");

    const pos = new Map<string, { x: number; y: number }>();
    const place = (list: GraphNode[], x: number) => {
      // 纵向均匀分布：总高由政策数决定，三列共用同一套纵向刻度
      list.forEach((n, i) => {
        const step = (Math.max(policies.length, 8) * ROW_H) / Math.max(list.length, 1);
        pos.set(n.id, { x, y: TOP + i * step + step / 2 });
      });
    };
    place(rights, COL_X.right);
    place(rules, COL_X.rule);
    place(policies, COL_X.policy);

    const height = TOP + Math.max(policies.length, 8) * ROW_H + 20;
    return { policies, rules, rights, pos, height };
  }, [data]);

  const dim = (n: GraphNode) =>
    audience !== "all" && n.type === "policy" && n.audience !== audience;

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

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策知识图谱" step={56} />
        <Reveal variant="blur" delay={150} as="p">
          把「政策原文 → 规则库 → 能享什么」三层连起来。连线只表示真实建模关系，
          没建模的政策不会画成虚线假装覆盖，而是单列在右下角。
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
          <span className="kg-gap">未建模 {data.stats.rule_like_unmodelled}</span>
        </div>
      </div>

      <div className="kg-layout">
        <div className="card kg-canvas">
          <svg viewBox={`0 0 880 ${layout.height}`} className="kg-svg" role="img" aria-label="政策知识图谱">
            {data.edges.map((e, i) => {
              const from = layout.pos.get(e.source);
              const to = layout.pos.get(e.target);
              if (!from || !to) return null;
              const midX = (from.x + to.x) / 2;
              const isModels = e.kind === "models";
              const isSupports = e.kind === "supports";
              return (
                <path
                  key={`${e.source}-${e.target}-${i}`}
                  d={`M ${from.x} ${from.y} C ${midX} ${from.y}, ${midX} ${to.y}, ${to.x} ${to.y}`}
                  className={`kg-edge ${isModels ? "models" : isSupports ? "supports" : e.kind}`}
                  opacity={isModels || isSupports ? 0.55 : 0.22}
                />
              );
            })}

            {data.nodes.map((n) => {
              const p = layout.pos.get(n.id);
              if (!p) return null;
              const label = n.title.length > 20 ? `${n.title.slice(0, 20)}…` : n.title;
              const isPolicy = n.type === "policy";
              return (
                <g
                  key={n.id}
                  className={`kg-node ${n.type}${dim(n) ? " dim" : ""}${active?.id === n.id ? " active" : ""}`}
                  onClick={() => setActive(n)}
                >
                  {isPolicy ? (
                    <>
                      <circle cx={p.x} cy={p.y} r={5} className="kg-dot" />
                      <text x={p.x + 12} y={p.y + 4} textAnchor="start" className="kg-label">
                        {label}
                      </text>
                    </>
                  ) : (
                    <>
                      <rect
                        x={p.x - 84}
                        y={p.y - 14}
                        width={168}
                        height={28}
                        rx={14}
                        className="kg-pill"
                      />
                      <text x={p.x} y={p.y + 4} textAnchor="middle" className="kg-pill-label">
                        {n.title.length > 12 ? `${n.title.slice(0, 12)}…` : n.title}
                      </text>
                      {n.type === "rule" && n.version ? (
                        <text x={p.x} y={p.y + 24} textAnchor="middle" className="kg-sub">
                          v{n.version}
                        </text>
                      ) : null}
                    </>
                  )}
                </g>
              );
            })}
          </svg>
          <div className="kg-legend">
            <span><i className="lg-policy" />政策原文</span>
            <span><i className="lg-rule" />规则库</span>
            <span><i className="lg-right" />可享权益</span>
            <span><i className="lg-line" />建模关系</span>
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
                    <li><span>面向</span>{active.audience === "b" ? "企业" : "个人"}</li>
                    <li><span>字数</span>{active.chars} 字</li>
                    <li>
                      <span>建模状态</span>
                      {active.coverage === "modelled"
                        ? "已建模"
                        : active.coverage === "rule_like_unmodelled"
                          ? "规则型，尚未建模"
                          : "纲领/叙述型，无需建模"}
                    </li>
                    <li><span>被引用</span>{active.in_degree} 次</li>
                  </ul>
                ) : active.type === "rule" ? (
                  <ul className="kg-kv">
                    <li><span>版本</span>v{active.version}</li>
                    <li><span>生效</span>{active.effective_from || "—"}</li>
                    <li><span>核验</span>{active.verified_at || "—"}</li>
                    <li><span>来源</span>{active.source}</li>
                    <li><span>覆盖政策</span>{active.policy_count} 份</li>
                  </ul>
                ) : (
                  <ul className="kg-kv">
                    <li><span>说明</span>{active.desc}</li>
                    <li><span>依据</span>{active.clause}</li>
                  </ul>
                )}
              </div>
            ) : (
              <div className="empty">点图上的任一节点查看详情。</div>
            )}
          </div>

          <div className="card">
            <div className="card-title">
              未建模的规则型政策
              <small>{data.gaps.length} 份</small>
            </div>
            <ul className="kg-gaps">
              {data.gaps.map((g) => (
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
