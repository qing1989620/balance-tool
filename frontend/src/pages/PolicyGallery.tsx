import { useMemo, useState } from "react";
import { HorizontalScroll, Reveal, SplitText, Stagger } from "../motion";
import { POLICIES, type Audience } from "../data/policies";

type Filter = "all" | Audience;

const FILTERS: { key: Filter; label: string; hint: string }[] = [
  { key: "all", label: "全部", hint: `${POLICIES.length} 条` },
  { key: "c", label: "个人", hint: "C 端" },
  { key: "b", label: "机构", hint: "B 端" },
];

function initialFilter(): Filter {
  const a = new URLSearchParams(window.location.search).get("audience");
  return a === "c" || a === "b" ? a : "all";
}

export default function PolicyGallery() {
  const [filter, setFilter] = useState<Filter>(initialFilter);

  const choose = (next: Filter) => {
    setFilter(next);
    const url = new URL(window.location.href);
    if (next === "all") url.searchParams.delete("audience");
    else url.searchParams.set("audience", next);
    window.history.replaceState(null, "", url);
  };

  const list = useMemo(
    () => (filter === "all" ? POLICIES : POLICIES.filter((p) => p.audience === filter)),
    [filter]
  );

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策长廊" step={56} />
        <Reveal variant="blur" delay={180} as="p">
          十二条正在生效的国家政策，每条对应一个真实痛点，都附官方文号与原文链接。
          横向拖动查看，点击卡片打开原文。
        </Reveal>
      </div>

      <Reveal variant="fade" className="gallery-bar">
        <div className="gallery-filters">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              className={`gallery-chip${filter === f.key ? " on" : ""}`}
              onClick={() => choose(f.key)}
            >
              {f.label}
              <span>{f.hint}</span>
            </button>
          ))}
        </div>
        <div className="gallery-hint">
          <span className="gallery-arrow" aria-hidden>←</span>
          横向拖动 / 滚轮
          <span className="gallery-arrow" aria-hidden>→</span>
        </div>
      </Reveal>

      <HorizontalScroll className="poster-track">
        {list.map((p, i) => (
          <a
            className="poster"
            data-tone={p.tone}
            key={p.id}
            href={p.link}
            target="_blank"
            rel="noreferrer"
          >
            <div className="poster-top">
              <span className="poster-index">{String(i + 1).padStart(2, "0")}</span>
              <span className="poster-tag">{p.audience === "c" ? "个人" : "机构"}</span>
            </div>

            <div className="poster-figure">
              <span className="poster-num">{p.figure}</span>
              <span className="poster-unit">{p.figureUnit}</span>
            </div>

            <div className="poster-pain">{p.pain}</div>

            <div className="poster-body">
              <div className="poster-title">{p.title}</div>
              <div className="poster-doc">{p.docNo}</div>
              <ul className="poster-actions">
                {p.actions.map((a, idx) => (
                  <li key={idx}>{a}</li>
                ))}
              </ul>
            </div>

            <div className="poster-foot">
              <span>生效 {p.effective}</span>
              {p.deadline ? <span className="poster-deadline">截止 {p.deadline}</span> : null}
            </div>
          </a>
        ))}
      </HorizontalScroll>

      <Reveal variant="fade-up" className="gallery-note">
        <div className="gallery-note-title">为什么是这十二条</div>
        <div className="gallery-note-grid">
          <div>
            <strong>只上官方原文</strong>
            <p>文号、生效日、链接三者齐全才入墙；网络流传但查不到出处的“新规”一律不上。</p>
          </div>
          <div>
            <strong>痛点优先于条文</strong>
            <p>每条先写“哪一步会踩空”，再写政策依据。海报上的大字是可执行结论，不是条款编号。</p>
          </div>
          <div>
            <strong>C 端与 B 端共用底座</strong>
            <p>同一套规则库与推演引擎，个人算扣除与参保，机构算信用与退税。</p>
          </div>
        </div>
      </Reveal>

      <Stagger step={80} variant="fade-up" className="gallery-stats">
        <div className="card">
          <div className="metric-label">个人侧</div>
          <div className="metric-value">6</div>
          <div className="metric-sub">专项扣除 · 汇算 · 养老金 · 灵活就业 · 创业优惠</div>
        </div>
        <div className="card">
          <div className="metric-label">机构侧</div>
          <div className="metric-value">6</div>
          <div className="metric-sub">信用 · 留抵退税 · 实缴 · 残保金 · 年终奖</div>
        </div>
        <div className="card">
          <div className="metric-label">最早到期</div>
          <div className="metric-value">2027</div>
          <div className="metric-sub">6 月 30 日注册资本实缴 · 12 月 31 日三项优惠到期</div>
        </div>
      </Stagger>
    </>
  );
}
