import { useCallback, useEffect, useState } from "react";
import { api, errText } from "../api";
import type { AuditRecord, AuditRuleVersion, AuditStatus } from "../types";
import { Metric } from "../components/Field";
import { Reveal, SplitText } from "../motion";

function shortHash(value: string): string {
  return value ? `${value.slice(0, 10)}…${value.slice(-4)}` : "—";
}

function downloadJson(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export default function AuditChain() {
  const [status, setStatus] = useState<AuditStatus | null>(null);
  const [rules, setRules] = useState<AuditRuleVersion[]>([]);
  const [records, setRecords] = useState<AuditRecord[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [s, r, c] = await Promise.all([
        api.auditStatus(),
        api.auditRules(),
        api.auditChain(30),
      ]);
      setStatus(s);
      setRules(r);
      setRecords([...c].reverse());
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const exportProv = async (record: AuditRecord) => {
    setExporting(record.record_id);
    setError("");
    try {
      const result = await api.auditExport(record);
      downloadJson(`prov-${record.record_id}.json`, result);
    } catch (e) {
      setError(errText(e));
    } finally {
      setExporting("");
    }
  };

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="审计证据链" step={50} />
        <Reveal variant="blur" delay={160} as="p">
          每条确定性推演都会写入一条哈希链记录：输入哈希、输出哈希、规则版本、引擎 span 与条款引用。
          只存哈希，不落原始涉税数据；改任何一条都会断链。
        </Reveal>
      </div>

      {error ? <div className="callout bad">接口异常：{error}</div> : null}

      <div className="grid grid-3" style={{ marginBottom: 14 }}>
        <Metric label="链记录数" value={status?.records ?? 0} />
        <Metric label="完整性" value={status?.valid ? "通过" : status ? "异常" : "—"} tone={status?.valid ? "good" : "bad"} />
        <Metric label="链头" value={status?.head ? shortHash(status.head) : "空"} />
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">
            规则版本
            <small>校验和 + 生效区间；引擎只读编译结果</small>
          </div>
          <table className="tbl">
            <thead>
              <tr><th>规则集</th><th>版本</th><th>生效</th><th>校验和</th></tr>
            </thead>
            <tbody>
              {rules.map((rule) => (
                <tr key={rule.name}>
                  <td>{rule.name}</td>
                  <td>{rule.version}</td>
                  <td>{rule.effective_from}{rule.effective_to ? ` → ${rule.effective_to}` : " 起"}</td>
                  <td title={rule.checksum}>{shortHash(rule.checksum)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          <div className="card-title">
            最近记录
            <small>新记录在最上方；哈希可复制到 /audit/verify 验证</small>
          </div>
          {records.length === 0 ? (
            <div className="empty">还没有审计记录。先跑一次“联合决策 → 全量推演”，再回来刷新。</div>
          ) : (
            <table className="tbl">
              <thead>
                <tr><th>时间</th><th>动作</th><th>输入哈希</th><th>链哈希</th><th>导出</th></tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.record_id}>
                    <td>{record.created_at.replace("T", " ").slice(0, 19)}</td>
                    <td>{record.action}</td>
                    <td title={record.input_hash}>{shortHash(record.input_hash)}</td>
                    <td title={record.hash}>{shortHash(record.hash)}</td>
                    <td>
                      <button
                        className="btn"
                        style={{ padding: "4px 8px", fontSize: 11 }}
                        onClick={() => void exportProv(record)}
                        disabled={exporting === record.record_id}
                      >
                        {exporting === record.record_id ? "导出中…" : "PROV"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <div className="btn-row">
        <button className="btn" onClick={load} disabled={loading}>
          {loading ? "刷新中…" : "刷新审计链"}
        </button>
      </div>
    </>
  );
}
