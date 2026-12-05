import { useEffect, useState } from "react";
import { askPolicy, errText } from "../api";
import type { TaxAnswer } from "../types";
import { Reveal, ScrambleText, SplitText, Stagger, Typewriter } from "../motion";

const SAMPLES = [
  "因留抵税额导致连续零申报，会影响评 A 吗？",
  "社保欠缴会同时影响哪些事项？",
  "留抵退税对信用等级的要求是什么？",
  "修复信用最快需要多久？",
];

export default function PolicyQA() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<TaxAnswer | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const ask = async (q?: string) => {
    const text = (q ?? question).trim();
    if (!text) return;
    setQuestion(text);
    setLoading(true);
    setError("");
    try {
      setAnswer(await askPolicy(text));
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("demo") === "1") {
      void ask(SAMPLES[0]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const confidenceClass =
    answer?.confidence === "high" ? "badge good" : answer?.confidence === "medium" ? "badge warn" : "badge bad";

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策问答" step={62} />
        <Reveal variant="blur" delay={200} as="p">
          只依据本地规则库回答，每条结论必须带政策文号与条款；检索不到就明说，不猜。
          当前未配置模型时退回检索模式，仍然可用。
        </Reveal>
      </div>

      <div className="card">
        <div className="card-title">提问</div>
        <div style={{ display: "flex", gap: 10 }}>
          <input
            style={{
              flex: 1,
              height: 40,
              padding: "0 12px",
              border: "1px solid var(--line)",
              borderRadius: 9,
              fontSize: 14,
              outline: "none",
            }}
            placeholder="例如：社保欠缴修复后多久能恢复信用等级？"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && ask()}
          />
          <button className="btn" onClick={() => ask()} disabled={loading}>
            {loading ? <ScrambleText text="检索中…" speed={55} /> : "提问"}
          </button>
        </div>

        <div className="toolbar" style={{ marginTop: 14, marginBottom: 0 }}>
          {SAMPLES.map((s) => (
            <button key={s} className="chip" onClick={() => ask(s)}>
              {s}
            </button>
          ))}
        </div>
      </div>

      {error ? <div className="callout bad">{error}</div> : null}

      {answer ? (
        <Reveal variant="clip" className="card">
          <div className="card-title">
            回答
            <span className={confidenceClass}>置信度 {answer.confidence}</span>
          </div>
          <div style={{ fontSize: 15, fontWeight: 550, marginBottom: 12 }}>
            <Typewriter text={answer.conclusion} speed={26} />
          </div>

          {answer.basis.length > 0 ? (
            <>
              <div className="muted" style={{ marginBottom: 8 }}>政策依据</div>
              <Stagger step={90} variant="fade-up" className="qa-list">
                {answer.basis.map((b, i) => (
                  <div className="qa-item" key={i}>
                    <div className="qa-q" style={{ fontSize: 13.5 }}>{b.doc_no}</div>
                    {b.clause ? <div className="qa-cite">{b.clause}</div> : null}
                    {b.quote ? <div className="qa-a">{b.quote}</div> : null}
                  </div>
                ))}
              </Stagger>
            </>
          ) : (
            <div className="callout warn">未检索到政策依据，建议人工查询官方原文。</div>
          )}

          {answer.caveats.length > 0 ? (
            <>
              <div className="divider" />
              <div className="muted" style={{ marginBottom: 8 }}>适用条件与不确定性</div>
              <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-2)", fontSize: 13 }}>
                {answer.caveats.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </>
          ) : null}

          {answer.needs_human_review ? (
            <div className="callout warn" style={{ marginTop: 14 }}>
              本回答需持牌代账人员复核后方可用于业务判断，不构成税务意见。
            </div>
          ) : null}
        </Reveal>
      ) : null}
    </>
  );
}
