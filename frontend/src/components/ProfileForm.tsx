import { useState } from "react";
import type { DeductionInput, Industry, Profile } from "../types";
import { DEDUCTION_LABELS } from "../types";
import { Field } from "./Field";
import OcrImport from "./OcrImport";
import ScanEntryCard from "./ScanEntryCard";

const INDUSTRIES: Industry[] = [
  "制造业",
  "科学研究和技术服务业",
  "软件和信息技术服务业",
  "生态保护和环境治理业",
  "房地产开发经营业",
  "其他",
];

export function ProfileForm({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (p: Profile) => void;
}) {
  const set = <K extends keyof Profile>(key: K, value: Profile[K]) =>
    onChange({ ...profile, [key]: value });

  const setDeduction = (index: number, patch: Partial<DeductionInput>) => {
    const next = profile.deductions.map((d, i) => (i === index ? { ...d, ...patch } : d));
    onChange({ ...profile, deductions: next });
  };

  const addDeduction = () => {
    onChange({
      ...profile,
      deductions: [...profile.deductions, { item_id: "D03", months: 1, times: 0 }],
    });
  };

  const removeDeduction = (index: number) => {
    onChange({ ...profile, deductions: profile.deductions.filter((_, i) => i !== index) });
  };

  const [ocrOpen, setOcrOpen] = useState(false);

  // 只填可核对的标量字段；扣分项涉及"月数/次数"，识别文本里没有可靠口径，不自动填
  const applyOcr = (patch: Record<string, string | number>) => {
    onChange({ ...profile, ...(patch as Partial<Profile>) });
  };

  return (
    <>
      <ScanEntryCard open={ocrOpen} onToggle={() => setOcrOpen((v) => !v)} />
      {ocrOpen ? <OcrImport onApply={applyOcr} /> : null}

      <div className="form-grid">
        <Field label="企业名称">
          <input value={profile.name} onChange={(e) => set("name", e.target.value)} />
        </Field>
        <Field label="所属行业" hint="行业归属决定留抵退税比例">
          <select value={profile.industry} onChange={(e) => set("industry", e.target.value as Industry)}>
            {INDUSTRIES.map((i) => (
              <option key={i} value={i}>
                {i}
              </option>
            ))}
          </select>
        </Field>
        <Field label="实际生产经营年限">
          <input
            type="number"
            min={0}
            step={0.5}
            value={profile.established_years}
            onChange={(e) => set("established_years", Number(e.target.value))}
          />
        </Field>
        <Field label="起评分档位" hint="信息齐全100 / 仅常规记录93 / 其他90">
          <select
            value={profile.start_score_tier}
            onChange={(e) => set("start_score_tier", e.target.value as Profile["start_score_tier"])}
          >
            <option value="S1">100 分（信息齐全）</option>
            <option value="S2">93 分（仅常规记录）</option>
            <option value="S3">90 分（其他）</option>
          </select>
        </Field>
        <Field label="期末留抵税额（元）">
          <input
            type="number"
            min={0}
            value={profile.excess_input_credit}
            onChange={(e) => set("excess_input_credit", Number(e.target.value))}
          />
        </Field>
        <Field label="新增留抵税额（元）" hint="按所属行业和适用规则核对">
          <input
            type="number"
            min={0}
            value={profile.new_excess_credit}
            onChange={(e) => set("new_excess_credit", Number(e.target.value))}
          />
        </Field>
        <Field label="进项构成比例" hint="七类凭证 / 全部已抵扣进项，0-1">
          <input
            type="number"
            min={0}
            max={1}
            step={0.01}
            value={profile.input_ratio}
            onChange={(e) => set("input_ratio", Number(e.target.value))}
          />
        </Field>
        <Field label="社保欠缴金额（元）" hint="补缴成本，计入联合推演">
          <input
            type="number"
            min={0}
            value={profile.social_insurance_arrears}
            onChange={(e) => set("social_insurance_arrears", Number(e.target.value))}
          />
        </Field>
        <Field label="增值税零申报月数">
          <input
            type="number"
            min={0}
            value={profile.zero_declaration_months}
            onChange={(e) => set("zero_declaration_months", Number(e.target.value))}
          />
        </Field>
        <Field label="零申报原因" hint="留抵/加计抵减导致的零申报不影响评 A">
          <select
            value={profile.zero_declaration_reason}
            onChange={(e) => set("zero_declaration_reason", e.target.value as Profile["zero_declaration_reason"])}
          >
            <option value="留抵">留抵税额</option>
            <option value="加计抵减">加计抵减</option>
            <option value="季节性">季节性生产经营</option>
            <option value="政策性减免">政策性减免税</option>
            <option value="非正常">非正常原因</option>
          </select>
        </Field>
      </div>

      <div className="divider" />

      <div className="card-title" style={{ marginBottom: 6 }}>
        扣分记录
        <button className="chip" type="button" onClick={addDeduction}>
          + 添加一项
        </button>
      </div>
      <div className="muted" style={{ marginBottom: 8 }}>
        按扣分类型填写月数或次数。同一事项请勿重复录入。
      </div>

      {profile.deductions.length === 0 ? (
        <div className="empty">暂无扣分记录</div>
      ) : (
        profile.deductions.map((d, i) => (
          <div className="deduction-row" key={i}>
            <select aria-label={`第 ${i+1} 项扣分类型`} value={d.item_id} onChange={(e) => setDeduction(i, { item_id: e.target.value })}>
              {Object.entries(DEDUCTION_LABELS).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
            <input
              type="number"
              min={0}
              placeholder="月数" aria-label={`第 ${i+1} 项月数`}
              value={d.months}
              onChange={(e) => setDeduction(i, { months: Number(e.target.value) })}
            />
            <input
              type="number"
              min={0}
              placeholder="次数" aria-label={`第 ${i+1} 项次数`}
              value={d.times}
              onChange={(e) => setDeduction(i, { times: Number(e.target.value) })}
            />
            <button className="icon-btn" type="button" onClick={() => removeDeduction(i)} aria-label="删除">
              ×
            </button>
          </div>
        ))
      )}

      <div className="divider" />

      <div className="checks">
        <label className="check">
          <input
            type="checkbox"
            checked={profile.has_direct_d}
            onChange={(e) => set("has_direct_d", e.target.checked)}
          />
          存在直接判 D 情形
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={profile.has_fraud_record}
            onChange={(e) => set("has_fraud_record", e.target.checked)}
          />
          前 36 个月有骗税/虚开记录
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={profile.enjoyed_immediate_refund}
            onChange={(e) => set("enjoyed_immediate_refund", e.target.checked)}
          />
          2019-04-01 起享受过即征即退
        </label>
        <label className="check">
          <input
            type="checkbox"
            checked={!profile.can_account_accurately}
            onChange={(e) => set("can_account_accurately", !e.target.checked)}
          />
          账簿不健全、无法准确核算
        </label>
      </div>
    </>
  );
}
