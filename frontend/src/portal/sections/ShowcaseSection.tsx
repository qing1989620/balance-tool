/**
 * 政策依据：横向滚动 + 滚动吸附（清单 06）。
 *
 * 展示的是政策长廊里真实的七条政策（配图就是官方页面截图），
 * 跑马灯滚的是全量 29 份语料的真实标题——不做假数据装饰。
 */
import { Marquee } from "../../motion";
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
        <p className="portal-kicker">政策依据</p>
        <h2 className="portal-display">
          沿着测算依据，<em>查阅政策原文</em>
        </h2>
        <p className="portal-section-sub">
          横向浏览重点政策，选择文件后登录查看解读与原文出处。
        </p>
      </header>

      <div className="policy-shelf" tabIndex={0} role="region" aria-label="重点政策">
        {featured.map((p, i) => (
          <a href={`/?page=policy&id=${encodeURIComponent(p.id)}`} className="portal-policy-card portal-reveal" key={p.id}>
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
          </a>
        ))}
        <div className="portal-policy-more portal-reveal">
          <strong>{POLICIES.length}</strong>
          <span>条政策解读，覆盖个人与企业常用场景。</span>
        </div>
      </div>

      <div className="portal-showcase-marquee portal-reveal">
        <Marquee items={titles} speed={80} />
      </div>
    </section>
  );
}
