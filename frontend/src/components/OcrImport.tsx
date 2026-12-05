/**
 * 扫描录入：上传报表/发票照片，识别后给出字段建议。
 *
 * 刻意的两条限制：
 * 1. 不自动写入档案 —— 识别错一个数字，后面所有测算都跟着错，必须由人确认。
 * 2. 保留原文与行内片段 —— 用户能一眼看出"这个数是从哪来的"。
 */
import { useEffect, useRef, useState } from "react";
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

  return (
    <div className="ocr-box">
      <div className="ocr-head">
        <div>
          <strong>扫描录入（图片 → 自动识别）</strong>
          <span className="ocr-sub">
            支持 PNG / JPG，单张 4 MB 以内。识别结果只作填表建议，不会自动写入。
            {result?.quota ? ` 今日已用 ${result.quota.used_today}/${result.quota.daily_limit} 次。` : ""}
          </span>
        </div>
        <button
          className="btn-ghost"
          onClick={() => inputRef.current?.click()}
          disabled={loading || blocked}
          title={blocked ? "文字识别服务未开通" : undefined}
        >
          {loading ? "识别中…" : "上传图片"}
        </button>
        <input
          ref={inputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/bmp"
          style={{ display: "none" }}
          onChange={(e) => void pick(e.target.files?.[0])}
        />
      </div>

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
