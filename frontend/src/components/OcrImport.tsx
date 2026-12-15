/**
 * 扫描录入：上传报表/发票照片，识别后给出字段建议。
 *
 * 刻意的两条限制：
 * 1. 不自动写入档案 —— 识别错一个数字，后面所有测算都跟着错，必须由人确认。
 * 2. 保留原文与行内片段 —— 用户能一眼看出"这个数是从哪来的"。
 */
import { useEffect, useRef, useState, type DragEvent } from "react";
import { errText, ocrExtract, ocrStatus } from "../api";
import type { OcrFieldSuggestion, OcrResult, OcrStatus } from "../types";

export default function OcrImport({
  onApply,
  disabledHint,
}: {
  onApply: (patch: Record<string, string | number>) => void;
  disabledHint?: string;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<OcrResult | null>(null);
  const [error, setError] = useState("");
  const [applied, setApplied] = useState<string[]>([]);
  const [showText, setShowText] = useState(false);
  const [fileName, setFileName] = useState("");
  const [status, setStatus] = useState<OcrStatus | null>(null);
  const [dragOver, setDragOver] = useState(false);

  // 进来先问一次通不通。未开通就直接禁用上传 —— 让人选完图再被 503 打回很糟。
  useEffect(() => {
    let alive = true;
    ocrStatus()
      .then((s) => alive && setStatus(s))
      .catch(() => alive && setStatus(null));
    return () => {
      alive = false;
    };
  }, []);

  const blocked = status !== null && !status.enabled;

  const pick = async (file: File | undefined) => {
    if (!file) return;
    setError("");
    setResult(null);
    setApplied([]);
    setFileName(file.name);
    setLoading(true);
    try {
      const res = await ocrExtract(file);
      setResult(res);
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const apply = (f: OcrFieldSuggestion) => {
    onApply({ [f.field]: f.value });
    setApplied((prev) => (prev.includes(f.field) ? prev : [...prev, f.field]));
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    if (loading || blocked) return;
    void pick(e.dataTransfer.files?.[0]);
  };

  return (
    <div className="ocr-box">
      <div className="ocr-head">
        <span className="ocr-head-ico" aria-hidden="true">
          <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 8V5a2 2 0 0 1 2-2h3" />
            <path d="M16 3h3a2 2 0 0 1 2 2v3" />
            <path d="M21 16v3a2 2 0 0 1-2 2h-3" />
            <path d="M8 21H5a2 2 0 0 1-2-2v-3" />
            <path d="M8 12h8" />
            <path d="M12 8v8" />
          </svg>
        </span>
        <div>
          <strong>扫描录入</strong>
          <span className="ocr-sub">
            上传报表/发票照片自动识别，逐项确认后才写入档案。支持 PNG / JPG，单张 4 MB 以内。
            {result?.quota ? ` 今日已用 ${result.quota.used_today}/${result.quota.daily_limit} 次。` : ""}
          </span>
        </div>
      </div>

      <div
        className={`ocr-drop${dragOver ? " is-drag" : ""}${loading || blocked ? " disabled" : ""}`}
        role="button"
        tabIndex={blocked ? -1 : 0}
        aria-disabled={loading || blocked}
        onClick={() => {
          if (!loading && !blocked) inputRef.current?.click();
        }}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !loading && !blocked) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragEnter={(e) => {
          e.preventDefault();
          if (!loading && !blocked) setDragOver(true);
        }}
        onDragOver={(e) => e.preventDefault()}
        onDragLeave={(e) => {
          if (e.currentTarget === e.target) setDragOver(false);
        }}
        onDrop={onDrop}
      >
        <span className="ocr-drop-ico" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 16V4" />
            <path d="m7 9 5-5 5 5" />
            <path d="M4 16v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2" />
          </svg>
        </span>
        <span className="ocr-drop-copy">
          <strong>{loading ? "正在识别图片…" : dragOver ? "松开即可上传" : "点击选择图片，或把报表/发票拖到这里"}</strong>
          <span>识别结果只作填表建议，不会自动写入档案</span>
        </span>
        <span className="ocr-drop-btn">{loading ? "识别中…" : blocked ? "未开通" : "选择图片"}</span>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/bmp"
        style={{ display: "none" }}
        onChange={(e) => void pick(e.target.files?.[0])}
      />

      {blocked ? (
        <div className="ocr-hint">
          文字识别服务尚未开通（当前通道：{status?.provider || "none"}）。请先手动填写，
          或联系管理员在后台配置 OCR 通道。
        </div>
      ) : null}
      {disabledHint ? <div className="ocr-hint">{disabledHint}</div> : null}
      {fileName ? <div className="ocr-file">已选择：{fileName}</div> : null}
      {error ? <div className="callout warn" style={{ marginTop: 8 }}>{error}</div> : null}

      {result ? (
        <div className="ocr-result">
          {result.parsed.fields.length === 0 && !result.parsed.industry_hint ? (
            <div className="callout">
              没有识别出可用的字段。可以展开原文看看是不是图片太糊，或直接手动填写。
            </div>
          ) : (
            <div className="ocr-list">
              {result.parsed.industry_hint ? (
                <div className="ocr-row">
                  <div className="ocr-key">{result.parsed.industry_hint.label}</div>
                  <div className="ocr-val">{result.parsed.industry_hint.display}</div>
                  <div className="ocr-src">关键词命中</div>
                  <button
                    className={`ocr-apply${applied.includes("industry") ? " done" : ""}`}
                    onClick={() => apply(result.parsed.industry_hint as OcrFieldSuggestion)}
                  >
                    {applied.includes("industry") ? "已填入" : "填入"}
                  </button>
                </div>
              ) : null}

              {result.parsed.fields.map((f) => (
                <div className="ocr-row" key={f.field}>
                  <div className="ocr-key">{f.label}</div>
                  <div className="ocr-val">
                    {f.display}
                    {f.confidence === "medium" ? <em>（标签下一行取值，请核对）</em> : null}
                  </div>
                  <div className="ocr-src" title={f.line}>{f.line}</div>
                  <button
                    className={`ocr-apply${applied.includes(f.field) ? " done" : ""}`}
                    onClick={() => apply(f)}
                  >
                    {applied.includes(f.field) ? "已填入" : "填入"}
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="ocr-foot">
            <button className="link-btn" onClick={() => setShowText((v) => !v)}>
              {showText ? "收起识别原文" : "查看识别原文"}
            </button>
            <span className="muted">{result.parsed.note}</span>
          </div>

          {showText ? <pre className="ocr-text">{result.text}</pre> : null}
        </div>
      ) : null}
    </div>
  );
}
