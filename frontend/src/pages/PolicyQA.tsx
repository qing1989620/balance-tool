import { FlowCard, modes } from "./FiscalFlow";
import type { FiscalMode, CaseSchema, CaseInputs, Profile } from "../types";
import { ChatText } from "../ChatText";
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
import { NetworkView } from "./SkillMap";
import { uploadPrivate, downloadPrivate } from "../api";
import type { MyFiles, PrivateFile } from "../types";
import {
  PanelLeft,
  SquarePen,
  Search,
  Paperclip,
  FileText,
  BookMarked,
  ArrowUp,
  X,
  ChevronDown,
  Copy,
  Trash2,
  PencilLine,
  ArrowLeft,
  FolderLock,
  Download,
  Check,
  Wallet,
  MessageSquareText,
  ArrowUpRight,
  Plus,
  Calculator,
  FileCheck2,
  Scale,
} from "lucide-react";
import "./conversation.css";

function size(n: number) {
  return n < 1024
    ? n + " B"
    : n < 1048576
      ? (n / 1024).toFixed(1) + " KB"
      : (n / 1048576).toFixed(1) + " MB";
}

function groupBasis(basis: NonNullable<QaMessageDto["answer"]>["basis"]) {
  const map = new Map<
    string,
    { docNo: string; clauses: string[]; quote: string }
  >();
  basis.forEach((b) => {
    const cur = map.get(b.doc_no) ?? {
      docNo: b.doc_no,
      clauses: [],
      quote: b.quote,
    };
    if (b.clause && !cur.clauses.includes(b.clause)) cur.clauses.push(b.clause);
    map.set(b.doc_no, cur);
  });
  return [...map.values()];
}

const fmtDay = (iso: string) =>
  new Date(iso).toLocaleDateString("zh-CN", {
    month: "numeric",
    day: "numeric",
  });

export default function PolicyQA({
  profile,
  displayName,
  back,
}: {
  profile?: Profile;
  displayName: string;
  back: () => void;
}) {
  const [schema, setSchema] = useState<CaseSchema>();
  const [mode, setMode] = useState<FiscalMode>("auto");
  useEffect(() => {
    void api
      .qaSchema()
      .then(setSchema)
      .catch((e) => setError(errText(e)));
  }, []);

  const [sessions, setSessions] = useState<QaSessionDto[]>([]);
  const [activeId, setActiveId] = useState("");
  const [notes, setNotes] = useState<QaNoteDto[]>([]);
  const [points, setPoints] = useState<QaPointsDto | null>(null);
  const [claimingPoints, setClaimingPoints] = useState(false);
  const [input, setInput] = useState(
    () => new URLSearchParams(location.search).get("ask")?.slice(0, 400) ?? "",
  );
  const [loading, setLoading] = useState(false);
  const [booting, setBooting] = useState(true);
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState<"files" | "notes" | "points" | null>(
    null,
  );
  const [flash, setFlash] = useState("");
  const [phase, setPhase] = useState(0);
  const [query, filter] = useState("");
  const [rail, setRail] = useState(() => window.innerWidth > 800);
  const [store, setStore] = useState<MyFiles>();
  const [chosen, choose] = useState<PrivateFile[]>([]);
  const [progress, setProgress] = useState("");
  const [sending, setSending] = useState("");
  const [drag, setDrag] = useState(false);
  const [editId, rename] = useState("");
  const abort = useRef<AbortController | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const compose = useRef<HTMLTextAreaElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const active = useMemo(
    () => sessions.find((s) => s.id === activeId) ?? null,
    [sessions, activeId],
  );

  /* 首屏：把该账号的会话与笔记一次性取回；没有会话就建一个，避免对着空壳 */
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const [s, n, p] = await Promise.all([
          api.qaSessions(),
          api.qaNotes(),
          api.qaPoints(),
        ]);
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
    const stream = endRef.current?.closest<HTMLElement>(".pc-stream");
    const last = stream?.querySelectorAll<HTMLElement>(".pc-bot");
    if (stream && !loading && last?.length) {
      const el = last[last.length - 1];
      stream.scrollTop +=
        el.getBoundingClientRect().top -
        stream.getBoundingClientRect().top -
        12;
    } else if (stream) stream.scrollTop = stream.scrollHeight;
  }, [active?.msgs.length, loading, activeId, schema]);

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
    if (progress || loading) return;
    if (window.innerWidth <= 800) setRail(false);
    if (active && !active.msgs.length) {
      setInput("");
      choose([]);
      setMode("auto");
      compose.current?.focus();
      return;
    }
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

  const ask = async (q?: string, route = mode, facts?: CaseInputs) => {
    const files = facts ? [] : chosen;
    const text =
      (q ?? input).trim() ||
      (files.length ? "请阅读附件并梳理其中的财税要点。" : "");
    if (!text || loading || !activeId || progress) return;
    setSending(activeId);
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
      title:
        s.msgs.length === 0 && s.title === "新的对话"
          ? text.slice(0, 18)
          : s.title,
      msgs: [...s.msgs, userMsg],
    }));

    try {
      const answer = await askPolicy(text, {
        session_id: sid,
        message_id: userMsg.id,
        mode: files.length ? "policy" : route,
        facts,
        confirm: !!facts,
        file_ids: files.map((f) => f.id),
      });
      if (files.length) choose([]);
      const saved: QaMessageDto = answer.saved
        ? {
            ...answer.saved,
            role: "assistant",
            text: answer.conclusion,
            answer,
          }
        : await api.qaAddMessage(sid, {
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
        const saved = await api.qaAddMessage(sid, {
          role: "assistant",
          text: fallback,
        });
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
        doc_no: (msg.answer?.basis[0]?.doc_no ?? "问答记录").slice(0, 80),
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

  useEffect(() => {
    void api
      .qaFiles()
      .then(setStore)
      .catch((e) => setError(errText(e)));
  }, []);
  useEffect(() => {
    if (drawer) dialog.current?.showModal();
    else dialog.current?.close();
  }, [drawer]);
  useEffect(() => {
    abort.current?.abort();
    choose([]);
    setError("");
    setMode("auto");
    if (window.innerWidth <= 800) setRail(false);
  }, [activeId]);
  useEffect(() => {
    const el = compose.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(190, el.scrollHeight) + "px";
    }
  }, [input]);
  useEffect(() => () => abort.current?.abort(), []);
  useEffect(() => {
    const compact = window.matchMedia("(max-width:800px)");
    const resize = () => setRail(!compact.matches);
    compact.addEventListener("change", resize);
    return () => compact.removeEventListener("change", resize);
  }, []);
  const pending = !!progress || loading;
  const hasMsgs = !!active?.msgs.length;
  const latest = active?.msgs.filter((m) => m.answer?.workflow).at(-1)
    ?.answer?.workflow;
  const selectFile = (f: PrivateFile) => {
    if (chosen.some((x) => x.id === f.id))
      choose(chosen.filter((x) => x.id !== f.id));
    else if (chosen.length >= 5) toast("每轮最多引用 5 份附件");
    else choose([...chosen, f]);
  };
  async function upload(files: File[]) {
    if (pending || !files.length) return;
    if (chosen.length + files.length > 5) {
      setError("每轮最多引用 5 份附件");
      return;
    }
    const token = new AbortController();
    abort.current = token;
    setError("");
    try {
      for (const f of files) {
        if (!f.size) throw new Error("空文件无法上传");
        if (
          store &&
          !store.accepted.includes("." + f.name.split(".").pop()?.toLowerCase())
        )
          throw new Error(
            "暂不支持此格式，请选择图片、PDF、Office 文档或文本。",
          );
        setProgress(f.name + " · 0%");
        const item = await uploadPrivate(
          f,
          (p) => setProgress(f.name + " · " + p + "%"),
          token.signal,
        );
        choose((old) => [...old, item]);
      }
    } catch (e) {
      if (!token.signal.aborted) setError(errText(e));
    } finally {
      abort.current = null;
      setProgress("");
      void api
        .qaFiles()
        .then(setStore)
        .catch(() => {});
    }
  }
  async function delFile(f: PrivateFile) {
    if (
      !confirm("从私人附件中永久删除「" + f.name + "」？已有问答文字仍会保留。")
    )
      return;
    try {
      setStore(await api.qaRemoveFile(f.id));
      choose((list) => list.filter((item) => item.id !== f.id));
    } catch (e) {
      toast(errText(e));
    }
  }
  const history = sessions.filter(
    (s) =>
      !query.trim() ||
      s.title.includes(query.trim()) ||
      s.msgs.some((m) => m.text.includes(query.trim())),
  );
  const form = (
    <form
      className="pc-compose"
      onSubmit={(e) => {
        e.preventDefault();
        void ask();
      }}
    >
      {!!chosen.length && (
        <div className="pc-chips">
          {chosen.map((f) => (
            <button
              key={f.id}
              type="button"
              title={"取消引用 " + f.name}
              disabled={pending}
              onClick={() => selectFile(f)}
            >
              <FileText size={16} />
              <span>{f.name}</span>
              <X size={13} />
            </button>
          ))}
        </div>
      )}
      {progress && (
        <button
          type="button"
          className="pc-progress"
          onClick={() => abort.current?.abort()}
        >
          {progress} <X size={14} />
        </button>
      )}
      <textarea
        ref={compose}
        rows={1}
        maxLength={8000}
        value={input}
        aria-label="输入问题"
        placeholder={
          chosen.length
            ? "想了解这些材料中的哪些内容？"
            : "提问、粘贴截图，或上传需要解读的材料"
        }
        onPaste={(e) => {
          if (e.clipboardData.files.length) {
            e.preventDefault();
            void upload(Array.from(e.clipboardData.files));
          }
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            void ask();
          }
        }}
        onChange={(e) => setInput(e.target.value)}
      />
      <div className="pc-compose-tools">
        <input
          ref={fileInput}
          hidden
          type="file"
          multiple
          accept={store?.accepted.join(",")}
          onChange={(e) => {
            void upload(Array.from(e.target.files ?? []));
            e.target.value = "";
          }}
        />
        <button
          type="button"
          className="pc-clip"
          disabled={pending}
          onClick={() => fileInput.current?.click()}
          title="上传附件"
          aria-label="上传附件"
        >
          <Paperclip size={20} />
        </button>
        <label className="pc-mode">
          <WorkflowIcon />
          <span>{chosen.length ? "资料解读" : modes[mode]}</span>
          <ChevronDown size={14} />
          <select
            value={mode}
            disabled={pending || !!chosen.length}
            aria-label="任务类型"
            onChange={(e) => setMode(e.target.value as FiscalMode)}
          >
            {Object.entries(modes).map(([key, v]) => (
              <option value={key} key={key}>
                {v}
              </option>
            ))}
          </select>
        </label>
        {!chosen.length && mode !== "auto" && mode !== "policy" && (
          <button
            type="button"
            className="pc-fields"
            onClick={() => void ask("开始" + modes[mode])}
            disabled={pending}
          >
            填写资料
          </button>
        )}
        <button
          className="pc-send"
          type="submit"
          aria-label="发送"
          disabled={pending || booting || (!input.trim() && !chosen.length)}
        >
          <ArrowUp size={22} />
        </button>
      </div>
    </form>
  );
  const showFiles = () => {
    setDrawer("files");
    void api
      .qaFiles()
      .then(setStore)
      .catch((e) => toast(errText(e)));
  };
  const flowBtn = schema && <NetworkView schema={schema} flow={latest} />;
  return (
    <div
      className={"pc" + (rail ? " pc-wide" : "")}
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          setDrag(true);
        }
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        void upload(Array.from(e.dataTransfer.files));
      }}
    >
      {drag && (
        <div className="pc-drop" onDragLeave={() => setDrag(false)}>
          <span>
            <Paperclip />
            松开上传至私人附件
          </span>
        </div>
      )}
      {rail && (
        <button
          className="pc-mask"
          aria-label="关闭侧栏"
          onClick={() => setRail(false)}
        />
      )}
      <aside className="pc-rail">
        <div className="pc-brand">
          <button onClick={back} title="返回工作台">
            <img src="/logo.svg?v=ce1" alt="" />
            税无遗策
          </button>
          <button onClick={() => setRail(false)} aria-label="收起侧栏">
            <PanelLeft size={18} />
          </button>
        </div>
        <button
          disabled={pending}
          className="pc-new"
          onClick={() => void newSession()}
        >
          <SquarePen size={17} />
          新对话
          <Plus size={15} />
        </button>
        <label className="pc-find">
          <Search size={17} />
          <input
            value={query}
            onChange={(e) => filter(e.target.value)}
            placeholder="搜索历史对话"
          />
        </label>
        <button onClick={showFiles}>
          <FolderLock size={17} />
          我的附件 <small>{store ? size(store.used) : "—"}</small>
        </button>
        <button onClick={() => setDrawer("notes")}>
          <BookMarked size={17} />
          我的笔记 <small>{notes.length}</small>
        </button>
        <div className="pc-label">历史对话</div>
        <div className="pc-history">
          {history.map((s) => (
            <div key={s.id} className={s.id === activeId ? "current" : ""}>
              {editId === s.id ? (
                <input
                  autoFocus
                  defaultValue={s.title}
                  maxLength={60}
                  aria-label="对话标题"
                  onKeyDown={(e) => {
                    if (e.key === "Enter") e.currentTarget.blur();
                    if (e.key === "Escape") rename("");
                  }}
                  onBlur={async (e) => {
                    rename("");
                    try {
                      const a = await api.qaRename(s.id, e.target.value);
                      patchSession(s.id, (old) => ({ ...old, title: a.title }));
                    } catch (ex) {
                      toast(errText(ex));
                    }
                  }}
                />
              ) : (
                <>
                  <button
                    disabled={pending}
                    title={s.title}
                    onClick={() => {
                      setActiveId(s.id);
                      setInput("");
                      if (window.innerWidth <= 800) setRail(false);
                    }}
                  >
                    {s.title}
                  </button>
                  <div>
                    <button
                      disabled={pending}
                      title="重命名"
                      onClick={() => rename(s.id)}
                    >
                      <PencilLine size={13} />
                    </button>
                    <button
                      disabled={pending}
                      title="删除对话"
                      onClick={() => {
                        if (confirm("删除这段对话和对应笔记？私人附件会保留。"))
                          void removeSession(s.id);
                      }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
          {!history.length && (
            <p>{query ? "没有匹配的对话" : "还没有历史对话"}</p>
          )}
        </div>
        <div className="pc-account">
          <button onClick={() => setDrawer("points")}>
            <span>{displayName[0]}</span>
            <div>
              {displayName}
              <small>
                {points?.balance ?? "—"} 积分
                {points?.can_claim_today ? " · 今日可领取" : ""}
              </small>
            </div>
            <Wallet size={17} />
          </button>
          <button onClick={back}>
            <ArrowLeft size={16} />
            返回工作台
          </button>
        </div>
      </aside>
      <main className={"pc-main" + (hasMsgs ? "" : " pc-welcome")}>
        <header className="pc-header">
          <button
            className="pc-rail-open"
            onClick={() => setRail(true)}
            aria-label="展开侧栏"
          >
            <PanelLeft size={19} />
          </button>
          <strong>政策问答</strong>
          <span className="pc-header-sub">税无遗策</span>
          <div>
            {flowBtn}
            <button onClick={showFiles} className="pc-store">
              <FolderLock size={16} />
              <span>对话附件</span>
            </button>
            <button
              onClick={() => void newSession()}
              title="新对话"
              disabled={pending}
            >
              <SquarePen size={18} />
            </button>
          </div>
        </header>
        {hasMsgs ? (
          <section className="pc-stream">
            <div className="pc-page">
              {active?.msgs.map((m) =>
                m.role === "user" ? (
                  <div className="pc-me" key={m.id}>
                    {m.text}
                  </div>
                ) : (
                  <article className="pc-bot" key={m.id} id={"qa-msg-" + m.id}>
                    <img src="/logo.svg?v=ce1" alt="税无遗策" />
                    <div className="pc-reply">
                      {!!m.answer?.attachments?.length && (
                        <div className="pc-inline-files">
                          {m.answer.attachments.map((f) => (
                            <button
                              disabled={
                                pending ||
                                !store?.items.some((i) => i.id === f.id)
                              }
                              key={f.id}
                              title="本轮再次引用"
                              onClick={() => selectFile(f)}
                            >
                              <Paperclip size={13} />
                              {f.name}
                            </button>
                          ))}
                        </div>
                      )}
                      <ChatText text={m.answer?.conclusion ?? m.text} />
                      {schema && m.answer?.workflow && (
                        <FlowCard
                          latest={active.msgs.at(-1)?.id === m.id}
                          answer={m.answer}
                          schema={schema}
                          profile={profile}
                          busy={pending}
                          onRun={(route, data) =>
                            void ask(
                              "已核对资料，开始" + modes[route],
                              route,
                              data,
                            )
                          }
                        />
                      )}
                      {!!m.answer?.basis?.length && (
                        <details className="pc-evidence">
                          <summary>
                            政策依据 · {groupBasis(m.answer.basis).length} 份
                          </summary>
                          {groupBasis(m.answer.basis).map((b, j) => (
                            <p key={j}>
                              <b>
                                {b.docNo} {b.clauses.join("、")}
                              </b>
                              <br />
                              {b.quote}
                            </p>
                          ))}
                        </details>
                      )}
                      {!!m.answer?.references?.length && (
                        <details className="pc-evidence">
                          <summary>延伸阅读 · 日报资料</summary>
                          {m.answer.references.map((r) => (
                            <p key={r.url}>
                              <a
                                href={r.url}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                {r.title} ↗
                              </a>
                              　{r.publisher}
                            </p>
                          ))}
                        </details>
                      )}
                      {!!m.answer?.caveats.length && (
                        <details className="pc-evidence">
                          <summary>适用条件与复核提示</summary>
                          {m.answer.caveats.map((c, j) => (
                            <p key={j}>{c}</p>
                          ))}
                        </details>
                      )}
                      <div className="pc-under">
                        <button onClick={() => void copyAnswer(m)}>
                          <Copy size={14} />
                          复制
                        </button>
                        <button onClick={() => void saveNote(m)}>
                          <BookMarked size={14} />
                          {notes.some((n) => n.message_id === m.id)
                            ? "已保存"
                            : "保存笔记"}
                        </button>
                        <span>
                          {fmtDay(m.created_at)}　
                          {m.answer?.needs_human_review ? "建议复核" : ""}
                        </span>
                      </div>
                    </div>
                  </article>
                ),
              )}
              {loading && sending === activeId && (
                <p className="pc-wait" role="status">
                  {chosen.length
                    ? "正在阅读本轮附件…"
                    : ["正在理解问题…", "正在核对适用条件…", "正在整理回复…"][
                        phase
                      ]}
                </p>
              )}
              <div ref={endRef} />
            </div>
          </section>
        ) : (
          <section className="pc-greeting">
            <img src="/logo.svg?v=ce1" alt="" />
            <h1>今天想了解哪项政策？</h1>
          </section>
        )}
        <div className="pc-bottom">
          {error && (
            <div role="alert" className="pc-error">
              {error}{" "}
              <button onClick={() => setError("")}>
                <X size={14} />
              </button>
            </div>
          )}
          {form}
          {!hasMsgs && (
            <div className="pc-examples">
              {(
                [
                  [
                    FileCheck2,
                    "政策解读",
                    "留抵退税对信用等级有哪些要求？",
                    "policy",
                  ],
                  [
                    Calculator,
                    "退税测算",
                    "期末留抵 80 万元，可以退多少？",
                    "refund",
                  ],
                  [Scale, "方案比较", "现在申请还是等信用修复？", "paths"],
                ] as const
              ).map(([Sym, k, q, r]) => (
                <button
                  key={r}
                  disabled={pending || booting}
                  onClick={() => {
                    if (chosen.length) setInput(q);
                    else void ask(q, r);
                  }}
                >
                  <Sym size={17} />
                  <b>{k}</b>
                  <span>{q}</span>
                  <ArrowUpRight size={15} />
                </button>
              ))}
            </div>
          )}
          <p>
            {chosen.length
              ? "仅本轮引用的附件会提交至 DeepSeek。请先脱敏，复核后再采用。"
              : "会话随账号保存，请先脱敏。政策解读仅供参考。"}
          </p>
        </div>
      </main>
      <dialog
        className="pc-modal"
        ref={dialog}
        onClose={() => setDrawer(null)}
        onClick={(e) => {
          if (e.target === dialog.current) setDrawer(null);
        }}
      >
        <section>
          <header>
            <strong>
              {drawer === "files"
                ? "我的附件"
                : drawer === "notes"
                  ? "我的笔记"
                  : "问答积分"}
            </strong>
            <button onClick={() => setDrawer(null)} aria-label="关闭">
              <X size={18} />
            </button>
          </header>
          {drawer === "files" && (
            <>
              <div className="pc-meter">
                <span>私人空间</span>
                <b>{size(store?.used ?? 0)} / 100 MB</b>
              </div>
              <progress
                value={store?.used ?? 0}
                max={store?.quota ?? 104857600}
              />
              <p>
                仅你可在问答中访问。选择要引用的附件，发送时才会交给模型。删除附件不会删除原有回答。
              </p>
              <div className="pc-library">
                {store?.items.map((f) => (
                  <div key={f.id}>
                    <button
                      disabled={pending || f.received !== f.size}
                      className={chosen.some((x) => x.id === f.id) ? "on" : ""}
                      onClick={() => selectFile(f)}
                    >
                      {chosen.some((x) => x.id === f.id) ? (
                        <Check size={17} />
                      ) : (
                        <FileText size={17} />
                      )}
                      <div>
                        {f.name}
                        <small>
                          {size(f.size)} ·{" "}
                          {f.received === f.size
                            ? fmtDay(f.updated_at)
                            : "上传未完成"}
                        </small>
                      </div>
                    </button>
                    {f.received === f.size && (
                      <button
                        title="下载"
                        onClick={() =>
                          void downloadPrivate(f).catch((e) =>
                            toast(errText(e)),
                          )
                        }
                      >
                        <Download size={16} />
                      </button>
                    )}
                    <button
                      title="删除附件"
                      disabled={pending}
                      onClick={() => void delFile(f)}
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                ))}
                {!store?.items.length && (
                  <p>可以上传 PDF、图片、表格、Word、PPT 和文本。</p>
                )}
              </div>
              <footer>
                <button
                  onClick={() => {
                    setDrawer(null);
                    fileInput.current?.click();
                  }}
                  disabled={pending}
                >
                  <Plus size={16} />
                  上传附件
                </button>
                <button onClick={() => setDrawer(null)}>
                  完成 · {chosen.length} 份
                </button>
              </footer>
            </>
          )}
          {drawer === "notes" && (
            <div className="pc-library">
              {notes.map((n) => (
                <div key={n.id}>
                  <button onClick={() => jumpTo(n)}>
                    {n.text.slice(0, 130)}
                  </button>
                  <button
                    title="删除笔记"
                    onClick={() => void deleteNote(n.id)}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              ))}
              {!notes.length && (
                <p>点击回答下方的「保存笔记」，即可在这里回看。</p>
              )}
            </div>
          )}
          {drawer === "points" && (
            <PointsCard
              points={points}
              onRefresh={() => void refreshPoints()}
              onClaim={() => void claimPoints()}
              claiming={claimingPoints}
            />
          )}
          {flash && <p>{flash}</p>}
        </section>
      </dialog>
      {flash && !drawer && <div className="pc-toast">{flash}</div>}
    </div>
  );
}
function WorkflowIcon() {
  return <MessageSquareText size={15} />;
}
