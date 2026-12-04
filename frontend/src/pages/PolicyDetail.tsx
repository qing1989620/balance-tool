/**
 * 政策解读页。
 *
 * 内容分三块：官方页面截图（真实）、原文要点（人工整理自原文）、
 * 与平台功能的对应关系（why）。不做没有出处的分析。
 */
import { POLICIES } from "../data/policies";
import { POLICY_MEDIA } from "../data/policyMedia";
import { Reveal, SplitText } from "../motion";

export default function PolicyDetail({
  id,
  onBack,
  onNavigate,
}: {
  id: string;
  onBack: () => void;
  onNavigate: (page: "credit" | "refund" | "cportal" | "qa" | "gallery") => void;
}) {
  const policy = POLICIES.find((p) => p.id === id);
  const media = policy ? POLICY_MEDIA[policy.id] : undefined;

  if (!policy) {
    return (
      <div className="page-head">
        <h1>没有找到这条政策</h1>
        <p className="muted">可能是链接里的编号不对。</p>
        <button className="btn btn-ghost" onClick={onBack}>返回政策长廊</button>
      </div>
    );
  }

  const isB = policy.audience === "b";

  return (
    <>
      <div className="detail-back">
        <button className="btn btn-ghost" onClick={onBack}>← 返回</button>
        <span className={`stack-tag ${isB ? "is-b" : "is-c"}`}>{isB ? "企业" : "个人"}</span>
      </div>

      <div className="page-head">
        <SplitText as="h1" text={policy.title} step={26} />
        <Reveal as="p" delay={120}>
          <span className="muted">{policy.docNo}</span>
        </Reveal>
      </div>

      <div className="detail-grid">
        <div className="detail-main">
          {media && (
            <figure className="detail-figure">
              <img src={media.image} alt={`${policy.title} 官方页面截图`} />
              <figcaption>
                官方页面截图。图片仅为版式说明，正式引用请以原文为准。
              </figcaption>
            </figure>
          )}

          <section className="detail-block">
            <h2>这条政策在说什么</h2>
            <p className="detail-pain">{policy.pain}</p>
            <ul className="detail-points">
              {policy.actions.map((a) => (
                <li key={a}>{a}</li>
              ))}
            </ul>
          </section>

          {media && (
            <section className="detail-block">
              <h2>平台怎么用它</h2>
              <p>{media.why}</p>
            </section>
          )}

          <section className="detail-block">
            <h2>出处</h2>
            <p className="muted">
              文号：{policy.docNo}
              <br />
              生效：{policy.effective}
              {policy.deadline ? (
                <>
                  <br />
                  截止：{policy.deadline}
                </>
              ) : null}
            </p>
            <a className="btn" href={policy.link} target="_blank" rel="noopener noreferrer">
              打开官方原文 ↗
            </a>
          </section>
        </div>

        <aside className="detail-side">
          <div className="card">
            <div className="card-title">接着做什么</div>
            <p className="muted" style={{ fontSize: 12, lineHeight: 1.7 }}>
              这条政策对应的计算已经在平台里实现，可以直接带自己的数跑一遍。
            </p>
            <div className="detail-actions">
              {isB ? (
                <>
                  <button className="btn" onClick={() => onNavigate("refund")}>去测算退税</button>
                  <button className="btn btn-ghost" onClick={() => onNavigate("credit")}>体检信用等级</button>
                </>
              ) : (
                <>
                  <button className="btn" onClick={() => onNavigate("cportal")}>去个人工作台</button>
                  <button className="btn btn-ghost" onClick={() => onNavigate("qa")}>就这条政策提问</button>
                </>
              )}
              <button className="btn btn-ghost" onClick={() => onNavigate("gallery")}>看全部政策</button>
            </div>
          </div>

          <div className="card">
            <div className="card-title">阅读提醒</div>
            <p className="muted" style={{ fontSize: 12, lineHeight: 1.7 }}>
              上面三条要点是人工从原文整理的可执行项，不是全文。
              涉及具体金额与资格，务必点开官方原文核对，或到政策问答里追问。
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
