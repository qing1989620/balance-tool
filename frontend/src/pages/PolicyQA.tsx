/**
 * 政策问答：对话式工作台。
 *
 * 会话与笔记存在服务端（qa_sessions / qa_messages / qa_notes），
 * 同一账号在手机和电脑上看到同一份历史；不再依赖浏览器本地存储。
 *
 * 回答仍然只来自本地规则库：每条结论必须带政策文号与条款，检索不到就说没有依据。
 */
import {NetworkView,FlowCard,modes} from "./FiscalFlow";
import type {FiscalMode,CaseSchema,CaseInputs,Profile} from "../types";
import {ChatText} from "../ChatText";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  askPolicy,
  errText,
  type QaMessageDto,
  type QaNoteDto,
  type QaPointsDto,
  type QaSessionDto,
} from "../api";
import PointsCard from "../components/PointsCard";
import { Reveal, SplitText } from "../motion";

const SAMPLES = [
  "因留抵税额导致连续零申报，会影响评 A 吗？",
  "期末留抵80万元，修复信用后再申请还是现在申请？",
  "留抵退税对信用等级的要求是什么？",
  "修复信用最快需要多久？",
];

const CONF_TEXT: Record<string, string> = { high: "高置信", medium: "中置信", low: "低置信" };

function groupBasis(basis: NonNullable<QaMessageDto["answer"]>["basis"]) {
  const map = new Map<string, { docNo: string; clauses: string[]; quote: string }>();
  basis.forEach((b) => {
    const cur = map.get(b.doc_no) ?? { docNo: b.doc_no, clauses: [], quote: b.quote };
    if (b.clause && !cur.clauses.includes(b.clause)) cur.clauses.push(b.clause);
    map.set(b.doc_no, cur);
  });
  return [...map.values()];
}

const fmtDay = (iso: string) =>
  new Date(iso).toLocaleDateString("zh-CN", { month: "numeric", day: "numeric" });

export default function PolicyQA({profile}:{profile?:Profile}) {
  const [schema,setSchema]=useState<CaseSchema>();
  const [mode,setMode]=useState<FiscalMode>("auto");
  useEffect(()=>{void api.qaSchema().then(setSchema).catch(e=>setError(errText(e)))},[]);

  const [sessions, setSessions] = useState<QaSessionDto[]>([]);
  const [activeId, setActiveId] = useState("");
  const [notes, setNotes] = useState<QaNoteDto[]>([]);
  const [points, setPoints] = useState<QaPointsDto | null>(null);
  const [claimingPoints, setClaimingPoints] = useState(false);
  const [input, setInput] = useState(() => new URLSearchParams(location.search).get("ask")?.slice(0,400) ?? "");
  const [loading, setLoading] = useState(false);
  const [booting, setBooting] = useState(true);
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState<"sessions" | "notes" | null>(null);
  const [flash, setFlash] = useState("");
  const [phase, setPhase] = useState(0);
  const endRef = useRef<HTMLDivElement>(null);

  const active = useMemo(() => sessions.find((s) => s.id === activeId) ?? null, [sessions, activeId]);

  /* 首屏：把该账号的会话与笔记一次性取回；没有会话就建一个，避免对着空壳 */
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const [s, n, p] = await Promise.all([api.qaSessions(), api.qaNotes(), api.qaPoints()]);
        if (!alive) return;
        setNotes(n.items);
        setPoints(p);
        if (s.items.length) {
          setSessions(s.items);
          setActiveId(s.items[0].id);
        } else {
          const fresh = await api.qaCreateSession();
          if (!alive) return;
          setSessions([fresh]);
          setActiveId(fresh.id);
        }
      } catch (e) {
        if (alive) setError(errText(e));
      } finally {
        if (alive) setBooting(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    const stream=endRef.current?.parentElement;
    const last=stream?.querySelectorAll<HTMLElement>(".qa-row.bot");
    if(stream && !loading && last?.length){
      const el=last[last.length-1];
      stream.scrollTop+=el.getBoundingClientRect().top-stream.getBoundingClientRect().top-12;
    }else if(stream)stream.scrollTop=stream.scrollHeight;
  }, [active?.msgs.length, loading,activeId,schema]);

  /* 单次问答约 8—12 秒，等待期间给分段反馈，避免看起来卡死 */
  useEffect(() => {
    if (!loading) {
      setPhase(0);
      return;
    }
    const t1 = window.setTimeout(() => setPhase(1), 3200);
    const t2 = window.setTimeout(() => setPhase(2), 7200);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [loading]);

  const toast = (text: string) => {
    setFlash(text);
    window.setTimeout(() => setFlash(""), 1600);
  };

  const refreshPoints = async () => {
    try {
      setPoints(await api.qaPoints());
    } catch {
      /* 积分刷新失败不打断问答 */
    }
  };

  const claimPoints = async () => {
    setClaimingPoints(true);
    setError("");
    try {
      const res = await api.qaClaimPoints();
      setPoints(res);
      toast(res.message || "已领取今日积分");
    } catch (e) {
      setError(errText(e));
    } finally {
      setClaimingPoints(false);
    }
  };

  const newSession = async () => {
    try {
      const fresh = await api.qaCreateSession();
      setSessions((prev) => [fresh, ...prev]);
      setActiveId(fresh.id);
      setMode("auto");
      setInput("");
      setError("");
      setDrawer(null);
    } catch (e) {
      setError(errText(e));
    }
  };

  const removeSession = async (id: string) => {
    try {
      await api.qaDeleteSession(id);
    } catch (e) {
      setError(errText(e));
      return;
    }
    const rest = sessions.filter((s) => s.id !== id);
    setNotes((prev) => prev.filter((n) => n.session_id !== id));
    if (rest.length) {
      setSessions(rest);
      if (id === activeId) setActiveId(rest[0].id);
    } else {
      const fresh = await api.qaCreateSession();
      setSessions([fresh]);
      setActiveId(fresh.id);
    }
  };

  const patchSession = (id: string, fn: (s: QaSessionDto) => QaSessionDto) =>
    setSessions((prev) => prev.map((s) => (s.id === id ? fn(s) : s)));

  const ask = async (q?: string,route=mode,facts?:CaseInputs) => {
    const text = (q ?? input).trim();
    if (!text || loading || !activeId) return;
    setInput("");
    setError("");

    const sid = activeId;
    setLoading(true);
    // 先落用户消息，拿到服务端 id；失败就整体中止，不留下半条对话
    let userMsg: QaMessageDto;
    try {
      userMsg = await api.qaAddMessage(sid, { role: "user", text });
    } catch (e) {
      setLoading(false);
      setInput(text);
      setError(errText(e));
      return;
    }
    patchSession(sid, (s) => ({
      ...s,
      title: s.msgs.length === 0 && s.title === "新的对话" ? text.slice(0, 18) : s.title,
      msgs: [...s.msgs, userMsg],
    }));

    try {
      const answer = await askPolicy(text,{session_id:sid,message_id:userMsg.id,mode:route,facts,confirm:!!facts});
      const saved:QaMessageDto = answer.saved ? {...answer.saved,role:"assistant",text:answer.conclusion,answer} : await api.qaAddMessage(sid, {
        role: "assistant",
        text: answer.conclusion,
        answer,
      });
      patchSession(sid, (s) => ({ ...s, msgs: [...s.msgs, saved] }));
    } catch (e) {
      const msg = errText(e);
      setError(msg);
      const fallback = `这次问答未完成。\n${msg}`;
      try {
        const saved = await api.qaAddMessage(sid, { role: "assistant", text: fallback });
        patchSession(sid, (s) => ({ ...s, msgs: [...s.msgs, saved] }));
      } catch {
        patchSession(sid, (s) => ({
          ...s,
          msgs: [
            ...s.msgs,
            {
              id: `local-${Date.now()}`,
              role: "assistant",
              text: fallback,
              answer: null,
              created_at: new Date().toISOString(),
            },
          ],
        }));
      }
    } finally {
      setLoading(false);
      setDrawer(null);
      void refreshPoints();
    }
  };

  const saveNote = async (msg: QaMessageDto) => {
    if (notes.some((n) => n.message_id === msg.id)) {
      toast("这条已经存过了");
      return;
    }
    try {
      const note = await api.qaAddNote({
        session_id: activeId,
        message_id: msg.id,
        text: msg.answer?.conclusion ?? msg.text,
        doc_no: msg.answer?.basis[0]?.doc_no ?? "未标注出处",
      });
      setNotes((prev) => [note, ...prev]);
      toast("已存入笔记");
    } catch (e) {
      setError(errText(e));
    }
  };

  const deleteNote = async (id: string) => {
    try {
      await api.qaDeleteNote(id);
      setNotes((prev) => prev.filter((n) => n.id !== id));
    } catch (e) {
      setError(errText(e));
    }
  };

  const jumpTo = (n: QaNoteDto) => {
    setActiveId(n.session_id);
    setDrawer(null);
    window.setTimeout(() => {
      const el = document.getElementById(`qa-msg-${n.message_id}`);
      el?.scrollIntoView({ behavior: "smooth", block: "center" });
      el?.classList.add("qa-flash");
      window.setTimeout(() => el?.classList.remove("qa-flash"), 1400);
    }, 140);
  };

  const copyAnswer = async (msg: QaMessageDto) => {
    const a = msg.answer;
    const body = a
      ? `${a.conclusion}\n\n依据：\n${a.basis.map((b) => `· ${b.doc_no} ${b.clause}：${b.quote}`).join("\n")}`
      : msg.text;
    try {
      await navigator.clipboard.writeText(body);
      toast("已复制结论与依据");
    } catch {
      toast("复制失败，可手动选中文本");
    }
  };

  const hasMsgs = (active?.msgs.length ?? 0) > 0;

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="政策问答" step={62} />
        <Reveal variant="blur" delay={200} as="p">
          查阅政策依据，或核对企业资料后模拟信用、退税和申请路径。每家企业请单独建会话。
        </Reveal>
      </div>

      <div className="qa-shell">
        <aside className={`qa-side${drawer === "sessions" ? " open" : ""}`}>
          <button className="qa-new" onClick={() => void newSession()}>
            <span>＋</span> 新建对话
          </button>
          <div style={{ margin: "10px 0 12px" }}>
            <PointsCard
              points={points}
              onRefresh={() => void refreshPoints()}
              onClaim={() => void claimPoints()}
              claiming={claimingPoints}
            />
          </div>
          <div className="qa-side-label">历史会话</div>
          <ul className="qa-list">
            {sessions.map((s) => (
              <li key={s.id} className={s.id === activeId ? "on" : ""}>
                <button
                  className="qa-item"
                  onClick={() => {
                    setActiveId(s.id);
                    setDrawer(null);
                  }}
                >
                  <span className="qa-item-title">{s.title}</span>
                  <span className="qa-item-sub">
                    {s.msgs.length ? `${Math.ceil(s.msgs.length / 2)} 轮` : "空对话"} ·{" "}
                    {fmtDay(s.updated_at)}
                  </span>
                </button>
                <button
                  className="qa-del"
                  onClick={() => void removeSession(s.id)}
                  aria-label="删除会话"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <section className="qa-main card">
          <div className="qa-main-head">
            <div className="qa-main-title">
              <strong>{active?.title ?? "新的对话"}</strong>
              <span className="qa-main-sub">
                {booting
                  ? "正在加载历史…"
                  : hasMsgs
                    ? `${Math.ceil((active?.msgs.length ?? 0) / 2)} 轮对话`
                    : "从一个具体问题开始"}
              </span>
            </div>
            <div className="qa-head-actions">
              <button
                className="qa-ghost"
                onClick={() => void refreshPoints()}
                title="问答按当次模型成本扣积分；每日赠送 150 积分，7 天后过期"
              >
                积分 {points?.balance ?? "—"}
              </button>
              <button className="qa-ghost" onClick={() => setDrawer("sessions")}>
                会话
              </button>
              <button className="qa-ghost" onClick={() => setDrawer("notes")}>
                笔记 {notes.length}
              </button>
            </div>
          </div>

          <div className="fc-toolbar">
            <select aria-label="任务类型" value={mode} onChange={e=>setMode(e.target.value as FiscalMode)}>
              {Object.entries(modes).map(([k,label])=><option key={k} value={k}>{label}</option>)}
            </select>
            {mode!=="auto"&&mode!=="policy"&&<button className="fc-action" disabled={loading||booting} onClick={()=>void ask("开始"+modes[mode])}>填写资料</button>}
            {schema&&<NetworkView schema={schema} flow={active?.msgs.filter(m=>m.answer?.workflow).at(-1)?.answer?.workflow}/>}
          </div>
          <div className="qa-stream">
            {!hasMsgs && !booting && (
              <div className="qa-empty">
                <p className="qa-empty-title">可以从这几类问题开始</p>
                <div className="qa-samples">
                  {SAMPLES.map((s) => (
                    <button key={s} className="qa-sample" onClick={() => void ask(s)}>
                      {s}
                    </button>
                  ))}
                </div>
                <p className="qa-empty-note">
                  可以直接问政策，也可以在上方选择测算任务，核对资料后再计算。不同企业请分开会话。
                </p>
              </div>
            )}

            {active?.msgs.map((m) =>
              m.role === "user" ? (
                <div key={m.id} id={`qa-msg-${m.id}`} className="qa-row me">
                  <div className="qa-bubble me">{m.text}</div>
                </div>
              ) : (
                <div key={m.id} id={`qa-msg-${m.id}`} className="qa-row bot">
                  <div className="qa-bubble bot">
                    <div className="qa-answer"><ChatText text={m.answer?.conclusion ?? m.text}/></div>

                    {schema&&m.answer?.workflow&&<FlowCard latest={active.msgs.at(-1)?.id===m.id} answer={m.answer} schema={schema} profile={profile} busy={loading}
                      onRun={(route,data)=>void ask("已核对资料，开始"+modes[route],route,data)}/>}
                    {m.answer?.references?.length ? (
                      <details className="qa-fold">
                        <summary>日报资料库 · 延伸阅读（非判定依据）</summary>
                        {m.answer.references.map(r => <p key={r.url}><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a><br/><small>{r.publisher}　{r.published}　{r.category}</small></p>)}
                      </details>
                    ) : null}
                    {m.answer?.basis.length ? (
                      <details className="qa-fold">
                        <summary>
                          依据 {groupBasis(m.answer.basis).length} 条
                          <span className="qa-fold-hint">展开看文号与条款</span>
                        </summary>
                        <ul className="qa-basis">
                          {groupBasis(m.answer.basis).map((b, i) => (
                            <li key={i}>
                              <code>{b.docNo}</code>
                              {b.clauses.length ? <span>{b.clauses.join("；")}</span> : null}
                              {b.quote ? <em>{b.quote}</em> : null}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}

                    {m.answer?.caveats.length ? (
                      <details className="qa-fold">
                        <summary>适用条件与不确定性 {m.answer.caveats.length} 条</summary>
                        <ul className="qa-caveats">
                          {m.answer.caveats.map((c, i) => (
                            <li key={i}>{c}</li>
                          ))}
                        </ul>
                      </details>
                    ) : null}

                    <div className="qa-meta">
                      {m.answer && !m.answer.workflow?.fields ? (
                        <span className={`qa-conf ${m.answer.confidence}`}>
                          {CONF_TEXT[m.answer.confidence]}
                        </span>
                      ) : null}
                      {m.answer?.needs_human_review ? (
                        <span className="qa-flag">建议人工复核</span>
                      ) : null}
                      <span className="qa-meta-actions">
                        <button onClick={() => void copyAnswer(m)}>复制</button>
                        <button onClick={() => void saveNote(m)}>存笔记</button>
                      </span>
                    </div>
                  </div>
                </div>
              )
            )}

            {loading && (
              <div className="qa-row bot">
                <div className="qa-bubble bot loading">
                  <span className="dot" />
                  <span className="dot" />
                  <span className="dot" />
                  {["正在检索规则库…", "正在整理依据与条款…", "正在生成结论…"][phase] ??
                    "正在检索规则库…"}
                </div>
              </div>
            )}
            {error ? <div className="callout bad">{error}</div> : null}
            <div ref={endRef} />
          </div>

          <form
            className="qa-composer"
            onSubmit={(e) => {
              e.preventDefault();
              void ask();
            }}
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              maxLength={500} placeholder="问政策，或输入企业情况开始测算…"
              aria-label="输入问题"
            />
            <button type="submit" disabled={loading || !input.trim() || booting}>
              {loading ? "检索中" : "提问"}
            </button>
          </form>
          {flash ? <div className="qa-flash-tip">{flash}</div> : null}
        </section>

        <aside className={`qa-notes${drawer === "notes" ? " open" : ""}`}>
          <div className="qa-side-label">
            笔记本 <span className="badge">{notes.length}</span>
          </div>
          {notes.length === 0 ? (
            <p className="qa-notes-empty">
              在任意一条回答上点「存笔记」，这里会按时间倒序收好；点一条就能跳回原来的对话。
            </p>
          ) : (
            <ul className="qa-note-list">
              {notes.map((n) => (
                <li key={n.id}>
                  <button className="qa-note" onClick={() => jumpTo(n)}>
                    <span className="qa-note-doc">{n.doc_no}</span>
                    <span className="qa-note-text">{n.text}</span>
                    <span className="qa-note-time">{fmtDay(n.created_at)}</span>
                  </button>
                  <button
                    className="qa-del"
                    onClick={() => void deleteNote(n.id)}
                    aria-label="删除笔记"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        {drawer ? <div className="qa-scrim" onClick={() => setDrawer(null)} /> : null}
      </div>
    </>
  );
}
