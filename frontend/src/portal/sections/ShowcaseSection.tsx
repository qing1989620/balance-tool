/**
 * 政策底座：横向滚动 + 滚动吸附（清单 06）。
 *
 * 展示的是政策长廊里真实的七条政策（配图就是官方页面截图），
 * 跑马灯滚的是全量 29 份语料的真实标题——不做假数据装饰。
 */
import { HorizontalScroll, Marquee } from "../../motion";
import { POLICIES } from "../../data/policies";
import { FEATURED_POLICY_IDS, POLICY_MEDIA } from "../../data/policyMedia";

export function ShowcaseSection() {
  const featured = FEATURED_POLICY_IDS.map((id) => POLICIES.find((p) => p.id === id)).filter(
    (p): p is NonNullable<typeof p> => Boolean(p),
  );
  const titles = POLICIES.map((p) => `${p.title}（${p.docNo}）`);

  return (
    <section className="portal-section portal-showcase" id="showcase">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">政策底座</p>
        <h2 className="portal-display">
          推演的每一句话，都<em>能翻回原文</em>
        </h2>
        <p className="portal-section-sub">
          横向拖动查看重点政策；配图为官方页面真实截图，点击进入政策解读。
        </p>
      </header>

      <HorizontalScroll className="portal-hscroll">
        {featured.map((p, i) => (
          <article className="portal-policy-card portal-reveal" key={p.id}>
            <div className="portal-policy-card__shot">
              <img
                src={POLICY_MEDIA[p.id]?.image ?? `/policies/${p.id}.jpg`}
                alt={`${p.title} 官方页面`}
                loading={i < 3 ? "eager" : "lazy"}
              />
              <span className={`portal-policy-card__tag${p.audience === "b" ? "" : " is-c"}`}>
                {p.audience === "b" ? "企业" : "个人"}
              </span>
            </div>
            <div className="portal-policy-card__body">
              <h3>{p.title}</h3>
              <p className="portal-policy-card__doc">{p.docNo}</p>
            </div>
          </article>
        ))}
        <div className="portal-policy-more portal-reveal">
          <strong>{POLICIES.length}</strong>
          <span>条重点政策从 29 份语料原文中挑出，每天自动比对变化，只报警不改规则库。</span>
        </div>
      </HorizontalScroll>

      <div className="portal-showcase-marquee portal-reveal">
        <Marquee items={titles} speed={80} />
      </div>
    </section>
  );
}
