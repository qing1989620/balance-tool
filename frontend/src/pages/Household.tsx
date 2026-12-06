import { useEffect, useState } from "react";
import { api, errText } from "../api";
import type { HouseholdInput, HouseholdResult, HouseholdMember } from "../types";
import { Metric, yuan } from "../components/Field";
import { Reveal, SplitText } from "../motion";

const EMPTY_MEMBER = (name: string): HouseholdMember => ({
  name,
  annual_income: 0,
  social_insurance: 0,
  has_housing_loan: false,
  has_housing_rent: false,
  education_level: "none",
  medical_self_paid: 0,
  pension_deposit: 0,
});

const EMPTY: HouseholdInput = {
  members: [EMPTY_MEMBER("本人"), EMPTY_MEMBER("配偶")],
  children_count: 0,
  student_count: 0,
  elderly_count: 0,
  is_only_child: false,
  city_tier: "tier1",
  bonus: 0,
  bonus_owner: 0,
};

const HOUSING_LABEL: Record<string, string> = {
  housing_loan: "住房贷款利息",
  housing_rent: "住房租金",
};

export default function Household() {
  const [input, setInput] = useState<HouseholdInput>(EMPTY);
  const [result, setResult] = useState<HouseholdResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    void (async () => {
      try {
        const saved = await api.household();
        if (saved.payload) {
          setInput({ ...EMPTY, ...saved.payload });
        }
        if (saved.updated_at) {
          setSavedAt(new Date(saved.updated_at).toLocaleString("zh-CN"));
        }
      } catch (e) {
        setError(errText(e));
      }
    })();
  }, []);

  const updateMember = (index: number, patch: Partial<HouseholdMember>) => {
    setInput((prev) => ({
      ...prev,
      members: prev.members.map((member, i) => (i === index ? { ...member, ...patch } : member)),
    }));
  };

  const update = <K extends keyof HouseholdInput>(key: K, value: HouseholdInput[K]) => {
    setInput((prev) => ({ ...prev, [key]: value }));
  };

  const run = async () => {
    setLoading(true);
    setError("");
    try {
      setResult(await api.householdOptimize(input));
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  };

  const save = async () => {
    setSaving(true);
    setError("");
    try {
      const saved = await api.saveHousehold(input);
      setSavedAt(saved.updated_at ? new Date(saved.updated_at).toLocaleString("zh-CN") : new Date().toLocaleString("zh-CN"));
    } catch (e) {
      setError(errText(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="家庭联合优化" step={52} />
        <Reveal variant="blur" delay={160} as="p">
          把专项附加扣除、房贷/租金、年终奖、养老金放在一起，按家庭总税负最小求归属。
          结论是“给定收入下的最优分配”，不是税务筹划建议。
        </Reveal>
      </div>

      {error ? <div className="callout bad">接口异常：{error}</div> : null}

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">
            家庭成员
            <small>最多两人；共享扣除会按边际税率自动分配</small>
          </div>

          {input.members.map((member, index) => (
            <div key={index} className="card" style={{ boxShadow: "none", marginBottom: 14 }}>
              <div className="card-title" style={{ fontSize: 13 }}>{member.name}</div>
              <div className="form-grid">
                <label className="field">
                  <span>称呼</span>
                  <input
                    value={member.name}
                    onChange={(e) => updateMember(index, { name: e.target.value })}
                  />
                </label>
                <label className="field">
                  <span>年综合所得（元）</span>
                  <input
                    type="number"
                    min={0}
                    value={member.annual_income}
                    onChange={(e) => updateMember(index, { annual_income: Number(e.target.value) })}
                  />
                </label>
                <label className="field">
                  <span>三险一金个人缴纳（年）</span>
                  <input
                    type="number"
                    min={0}
                    value={member.social_insurance ?? 0}
                    onChange={(e) => updateMember(index, { social_insurance: Number(e.target.value) })}
                  />
                </label>
                <label className="field">
                  <span>继续教育</span>
                  <select
                    value={member.education_level ?? "none"}
                    onChange={(e) =>
                      updateMember(index, {
                        education_level: e.target.value as HouseholdMember["education_level"],
                      })
                    }
                  >
                    <option value="none">无</option>
                    <option value="degree">学历（学位）继续教育</option>
                    <option value="certificate">职业资格取证</option>
                  </select>
                </label>
                <label className="field">
                  <span>大病医疗自付（年）</span>
                  <input
                    type="number"
                    min={0}
                    value={member.medical_self_paid ?? 0}
                    onChange={(e) => updateMember(index, { medical_self_paid: Number(e.target.value) })}
                  />
                </label>
                <label className="field">
                  <span>个人养老金已缴存（年）</span>
                  <input
                    type="number"
                    min={0}
                    max={12000}
                    value={member.pension_deposit ?? 0}
                    onChange={(e) =>
                      updateMember(index, { pension_deposit: Math.min(12000, Number(e.target.value)) })
                    }
                  />
                </label>
              </div>

              <div className="btn-row" style={{ marginTop: 10 }}>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={Boolean(member.has_housing_loan)}
                    onChange={(e) => updateMember(index, { has_housing_loan: e.target.checked })}
                  />
                  有首套房贷
                </label>
                <label className="check">
                  <input
                    type="checkbox"
                    checked={Boolean(member.has_housing_rent)}
                    onChange={(e) => updateMember(index, { has_housing_rent: e.target.checked })}
                  />
                  有租房
                </label>
              </div>
            </div>
          ))}

          <div className="card-title" style={{ marginTop: 8 }}>共享扣除与年终奖</div>
          <div className="form-grid">
            <label className="field">
              <span>3 岁以下子女数</span>
              <input
                type="number"
                min={0}
                max={10}
                value={input.children_count ?? 0}
                onChange={(e) => update("children_count", Number(e.target.value))}
              />
            </label>
            <label className="field">
              <span>在读子女数</span>
              <input
                type="number"
                min={0}
                max={10}
                value={input.student_count ?? 0}
                onChange={(e) => update("student_count", Number(e.target.value))}
              />
            </label>
            <label className="field">
              <span>赡养老人数</span>
              <input
                type="number"
                min={0}
                max={10}
                value={input.elderly_count ?? 0}
                onChange={(e) => update("elderly_count", Number(e.target.value))}
              />
            </label>
            <label className="field">
              <span>城市档位（房租）</span>
              <select
                value={input.city_tier ?? "tier1"}
                onChange={(e) => update("city_tier", e.target.value as HouseholdInput["city_tier"])}
              >
                <option value="tier1">一类（1500/月）</option>
                <option value="tier2">二类（1100/月）</option>
                <option value="tier3">三类（800/月）</option>
              </select>
            </label>
            <label className="field">
              <span>年终奖（元）</span>
              <input
                type="number"
                min={0}
                value={input.bonus ?? 0}
                onChange={(e) => update("bonus", Number(e.target.value))}
              />
            </label>
            <label className="field">
              <span>年终奖归属</span>
              <select
                value={input.bonus_owner ?? 0}
                onChange={(e) => update("bonus_owner", Number(e.target.value))}
              >
                {input.members.map((member, index) => (
                  <option key={index} value={index}>{member.name}</option>
                ))}
              </select>
            </label>
            <label className="check" style={{ alignSelf: "end" }}>
              <input
                type="checkbox"
                checked={Boolean(input.is_only_child)}
                onChange={(e) => update("is_only_child", e.target.checked)}
              />
              独生子女（赡养老人）
            </label>
          </div>

          <div className="btn-row" style={{ marginTop: 14 }}>
            <button className="btn" onClick={run} disabled={loading}>
              {loading ? "计算中…" : "计算最优归属"}
            </button>
            <button className="btn" onClick={save} disabled={saving}>
              {saving ? "保存中…" : "保存到账号"}
            </button>
            {savedAt ? <span className="muted" style={{ fontSize: 12 }}>已保存：{savedAt}</span> : null}
          </div>
        </div>

        <div className="card">
          <div className="card-title">
            优化结果
            <small>期末总税负最小，不是“退得最多”</small>
          </div>
          {result ? (
            <>
              <div className="grid grid-3" style={{ marginBottom: 14 }}>
                <Metric label="优化后总税" value={yuan(result.optimized.total_tax)} tone="good" />
                <Metric label="基线总税" value={yuan(result.baseline.total_tax)} />
                <Metric label="节省" value={yuan(result.savings)} tone={result.savings > 0 ? "good" : undefined} />
              </div>

              <div className="card-title" style={{ fontSize: 13 }}>扣除归属</div>
              <table className="tbl">
                <thead>
                  <tr><th>项目</th><th>年度金额</th><th>归属</th></tr>
                </thead>
                <tbody>
                  {result.optimized.allocation.map((row, index) => (
                    <tr key={index}>
                      <td>{row.name}</td>
                      <td>{yuan(row.annual)}</td>
                      <td>{row.to}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="card-title" style={{ fontSize: 13, marginTop: 14 }}>成员税负</div>
              <table className="tbl">
                <thead>
                  <tr><th>成员</th><th>应纳税所得</th><th>税额</th><th>共享扣除</th></tr>
                </thead>
                <tbody>
                  {result.optimized.members.map((member, index) => (
                    <tr key={index}>
                      <td>{member.name}</td>
                      <td>{yuan(member.taxable)}</td>
                      <td>{yuan(member.tax)}</td>
                      <td>{yuan(member.shared_deduction)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="callout" style={{ marginTop: 14 }}>
                <strong>选择：</strong>
                {result.optimized.housing ? HOUSING_LABEL[result.optimized.housing] ?? result.optimized.housing : "无住房扣除"}
                {" · 年终奖 "}
                {result.optimized.bonus_mode === "separate" ? "单独计税" : result.optimized.bonus_mode === "merged" ? "并入综合所得" : "无"}
              </div>

              <ul style={{ margin: "12px 0 0", paddingLeft: 18, color: "var(--ink-2)", fontSize: 12.5 }}>
                {result.notes.map((note, index) => <li key={index}>{note}</li>)}
              </ul>
            </>
          ) : (
            <div className="empty">填左侧信息后点击“计算最优归属”</div>
          )}
        </div>
      </div>
    </>
  );
}
