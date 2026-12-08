/**
 * 首页堆叠轮播。
 *
 * 卡片是一张张真实政策页面的截图（官方站点首屏），点击中间那张进入政策解读页。
 * 侧面卡片点击只切换焦点，不跳转——避免误触。
 */
import { useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import { POLICIES } from "../data/policies";
import { FEATURED_POLICY_IDS, POLICY_MEDIA } from "../data/policyMedia";

export default function StackCarousel({ onOpen }: { onOpen: (id: string) => void }) {
  const items = useMemo(
    () =>
      FEATURED_POLICY_IDS.map((id) => POLICIES.find((p) => p.id === id))
        .filter((p): p is NonNullable<typeof p> => Boolean(p))
        .map((p) => ({ policy: p, media: POLICY_MEDIA[p.id] })),
    []
  );

  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused || items.length < 2) return;
    const timer = window.setInterval(() => {
      setIndex((i) => (i + 1) % items.length);
    }, 4600);
    return () => window.clearInterval(timer);
  }, [paused, items.length]);

  if (items.length === 0) return null;

  const step = (dir: 1 | -1) =>
    setIndex((i) => (i + dir + items.length) % items.length);

  return (
    <section
      className="stack-hero"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      aria-label="政策轮播"
    >
      <div className="stack-head">
        <span className="stack-eyebrow">Policy Brief</span>
        <h2>政策速览</h2>
        <p>从原文里挑出的七条，与平台能直接算的部分一一对应。</p>
      </div>

      <div className="stack-stage">
        <div className="stack-aura" aria-hidden="true">
          <i className="a1" />
          <i className="a2" />
          <i className="a3" />
        </div>
        {items.map(({ policy, media }, i) => {
          let off = i - index;
          const n = items.length;
          if (off > n / 2) off -= n;
          if (off < -n / 2) off += n;
          const abs = Math.abs(off);
          if (abs > 1) return null;

          const style: CSSProperties = {
            transform: `translate(-50%, -50%) translateX(${off * 46}%) rotateY(${off * -14}deg) scale(${
              1 - abs * 0.11
            })`,
            zIndex: 30 - abs * 10,
          };

          return (
            <article
              key={policy.id}
              className={`stack-card${off === 0 ? " is-active" : " is-dim"}`}
              style={style}
              onClick={() => (off === 0 ? onOpen(policy.id) : setIndex(i))}
              role="button"
              tabIndex={off === 0 ? 0 : -1}
              onKeyDown={(e) => {
                if (off === 0 && (e.key === "Enter" || e.key === " ")) {
                  e.preventDefault();
                  onOpen(policy.id);
                }
              }}
              aria-label={`${policy.title}${off === 0 ? "，点击查看政策解读" : ""}`}
            >
              <div className="stack-shot">
                <img src={media.image} alt={`${policy.title} 官方页面`} loading={i < 3 ? "eager" : "lazy"} />
                <span className={`stack-tag ${policy.audience === "b" ? "is-b" : "is-c"}`}>
                  {policy.audience === "b" ? "企业" : "个人"}
                </span>
              </div>
              <div className="stack-body">
                <div className="stack-kicker">
                  <span className="stack-figure">{policy.figure}</span>
                  <span className="stack-unit">{policy.figureUnit}</span>
                </div>
                <h3>{policy.title}</h3>
                <p className="stack-doc">{policy.docNo}</p>
                {off === 0 && <span className="stack-cta">查看政策解读 →</span>}
              </div>
            </article>
          );
        })}
      </div>

      <div className="stack-controls">
        <button className="stack-arrow" onClick={() => step(-1)} aria-label="上一张">
          ‹
        </button>
        <div className="stack-dots" role="tablist">
          {items.map((it, i) => (
            <button
              key={it.policy.id}
              className={`stack-dot${i === index ? " active" : ""}`}
              onClick={() => setIndex(i)}
              aria-label={`第 ${i + 1} 张：${it.policy.title}`}
              aria-selected={i === index}
              role="tab"
            />
          ))}
        </div>
        <button className="stack-arrow" onClick={() => step(1)} aria-label="下一张">
          ›
        </button>
      </div>

      <p className="stack-note">
        配图为政策原文页面的真实截图，点击卡片可查看解读要点与官方出处。
      </p>
    </section>
  );
}
