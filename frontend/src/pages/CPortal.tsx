import { useCallback, useEffect, useState } from "react";
import { api, errText, type QaPointsDto } from "../api";
import type {
  CProfile,
  DeductionCheckResult,
  PensionResult,
  TimelineItem,
} from "../types";
import { Metric, yuan } from "../components/Field";
import EmailBindCard from "../components/EmailBindCard";
import PointsCard from "../components/PointsCard";
import { Reveal, SplitText, Stagger } from "../motion";

const EMPTY: CProfile = {
  annual_income: 0,
  social_insurance: 0,
  city_tier: "tier1",
  has_housing_loan: false,
  has_housing_rent: false,
  children_count: 0,
  student_count: 0,
  elderly_count: 0,
  is_only_child: false,
  education_level: "none",
  medical_self_paid: 0,
  pension_deposit: 0,
};

const DEDUCTION_CODES = [
  ["childcare", "3 岁以下婴幼儿照护"],
  ["education", "子女教育"],
  ["continuing_edu", "继续教育"],
  ["medical", "大病医疗"],
  ["housing_loan", "住房贷款利息"],
  ["housing_rent", "住房租金"],
  ["elderly", "赡养老人"],
] as const;

export default function CPortal({ displayName }: { displayName: string }) {
  const [profile, setProfile] = useState<CProfile>(EMPTY);
  const [declared, setDeclared] = useState<string[]>([]);
  const [check, setCheck] = useState<DeductionCheckResult | null>(null);
  const [pension, setPension] = useState<PensionResult | null>(null);
  const [timeline, setTimeline] = useState<TimelineItem[]>([]);
  const [points, setPoints] = useState<QaPointsDto | null>(null);
  const [claimingPoints, setClaimingPoints] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState("");
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [p, d, c, pen, t, pts] = await Promise.all([
        api.cProfile(),
        api.declarations(),
        api.deductionCheck(),
        api.pension(),
        api.timeline(),
        api.qaPoints(),
      ]);
      setProfile(p);
      setDeclared(d.codes);
      setCheck(c);
      setPension(pen);
      setTimeline(t);
      setPoints(pts);
    } catch (e) {
      setError(errText(e));
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const claimPoints = async () => {
    setClaimingPoints(true);
    setError("");
    try {
      const res = await api.qaClaimPoints();
      setPoints(res);
    } catch (e) {
      setError(errText(e));
    } finally {
      setClaimingPoints(false);
    }
  };

  const save = async () => {
    setSaving(true);
    setError("");
    try {
      await api.saveCProfile(profile);
      await api.saveDeclarations(declared);
      await loadAll();
      setSavedAt(new Date().toLocaleTimeString("zh-CN"));
    } catch (e) {
      setError(errText(e));
    } finally {
      setSaving(false);
    }
  };

  const toggleDeclared = (code: string) => {
    setDeclared((prev) => (prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]));
  };

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text={`你好，${displayName}`} step={46} />
        <Reveal variant="blur" delay={160} as="p">
          填一次家庭与收入情况，系统按现行规则算出你应享受的扣除、漏填的损失，
          以及今年该在什么时候办什么。数据仅存于你的账号下。
        </Reveal>
      </div>

      {error ? <div className="callout bad">接口异常：{error}</div> : null}

      <EmailBindCard />
      <PointsCard
        points={points}
        onRefresh={() => void loadAll()}
        onClaim={() => void claimPoints()}
        claiming={claimingPoints}
      />

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">
            我的情况
            <small>改完点保存，右侧会重新计算</small>
          </div>

          <div className="form-grid">
            <label className="field">
              <span>年综合所得（元）</span>
              <input
                type="number"
                value={profile.annual_income}
                onChange={(e) => setProfile({ ...profile, annual_income: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>三险一金个人缴纳（年）</span>
              <input
                type="number"
                value={profile.social_insurance}
                onChange={(e) => setProfile({ ...profile, social_insurance: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>城市档位（影响房租扣除）</span>
              <select
                value={profile.city_tier}
                onChange={(e) => setProfile({ ...profile, city_tier: e.target.value as CProfile["city_tier"] })}
              >
                <option value="tier1">一类城市（1500/月）</option>
                <option value="tier2">二类城市（1100/月）</option>
                <option value="tier3">三类城市（800/月）</option>
              </select>
            </label>
            <label className="field">
              <span>继续教育</span>
              <select
                value={profile.education_level}
                onChange={(e) =>
                  setProfile({ ...profile, education_level: e.target.value as CProfile["education_level"] })
                }
              >
                <option value="none">无</option>
                <option value="degree">学历（学位）继续教育</option>
                <option value="certificate">职业资格取证</option>
              </select>
            </label>
            <label className="field">
              <span>3 岁以下子女数</span>
              <input
                type="number"
                min={0}
                max={10}
                value={profile.children_count}
                onChange={(e) => setProfile({ ...profile, children_count: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>在读子女数（3 岁–博士）</span>
              <input
                type="number"
                min={0}
                max={10}
                value={profile.student_count}
                onChange={(e) => setProfile({ ...profile, student_count: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>赡养老人数（60 岁以上）</span>
              <input
                type="number"
                min={0}
                max={10}
                value={profile.elderly_count}
                onChange={(e) => setProfile({ ...profile, elderly_count: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>大病医疗自付（年）</span>
              <input
                type="number"
                value={profile.medical_self_paid}
                onChange={(e) => setProfile({ ...profile, medical_self_paid: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>个人养老金已缴存（年，上限 12000）</span>
              <input
                type="number"
                min={0}
                max={12000}
                value={profile.pension_deposit}
                onChange={(e) =>
                  setProfile({ ...profile, pension_deposit: Math.min(12000, Number(e.target.value)) })
                }
              />
            </label>
          </div>

          <div className="checks" style={{ marginTop: 14 }}>
            <label className="check">
              <input
                type="checkbox"
                checked={profile.has_housing_loan}
                onChange={(e) => setProfile({ ...profile, has_housing_loan: e.target.checked })}
              />
              有首套住房贷款（勾选后不能同时享受房租）
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={profile.has_housing_rent}
                onChange={(e) => setProfile({ ...profile, has_housing_rent: e.target.checked })}
              />
              实际支付住房租金（未勾选则不计入，避免替你假设）
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={profile.is_only_child}
                onChange={(e) => setProfile({ ...profile, is_only_child: e.target.checked })}
              />
              独生子女（赡养老人可全额扣 3000）
            </label>
          </div>

          <div className="divider" />

          <div className="card-title" style={{ marginBottom: 8 }}>已申报的扣除项</div>
          <div className="declared-grid">
            {DEDUCTION_CODES.map(([code, label]) => (
              <label key={code} className={`declared-chip${declared.includes(code) ? " on" : ""}`}>
                <input
                  type="checkbox"
                  checked={declared.includes(code)}
                  onChange={() => toggleDeclared(code)}
                />
                {label}
              </label>
            ))}
          </div>

          <div className="btn-row">
            <button className="btn" onClick={save} disabled={saving}>
              {saving ? "保存中…" : "保存并重新计算"}
            </button>
            {savedAt ? <span className="muted">已保存 {savedAt}</span> : null}
          </div>
        </div>

        <div>
          {check ? (
            <>
              <Reveal variant="fade-up" className="card">
                <div className="card-title">
                  扣除体检
                  <small>
                    边际税率 {(check.marginal_rate * 100).toFixed(0)}% · Trace {check.trace.trace_id}
                  </small>
                </div>
                <div className="grid grid-2">
                  <Metric label="应扣合计" value={yuan(check.total_annual)} sub="按你的情况应享受" />
                  <Metric label="已申报" value={yuan(check.declared_annual)} tone="warn" sub="你在个税 App 报的" />
                  <Metric
                    label="漏扣金额"
                    value={yuan(check.missed_annual)}
                    tone={check.missed_annual > 0 ? "bad" : "good"}
                    sub={check.missed_items.length ? check.missed_items.join("、") : "无漏填"}
                  />
                  <Metric label="少省的税" value={yuan(check.lost_tax)} tone="bad" sub="漏填的直接代价" />
                </div>
                {check.missed_annual > 0 ? (
                  <div className="callout warn" style={{ marginTop: 14 }}>
                    你有 {check.missed_items.length} 项没申报，一年多扣 {yuan(check.missed_annual)} 元扣除额，
                    按 {Math.round(check.marginal_rate * 100)}% 税率算，相当于多缴 {yuan(check.lost_tax)} 元税。
                    在个税 App 补充填报后可在汇算时退回。
                  </div>
                ) : (
                  <div className="callout good" style={{ marginTop: 14 }}>
                    七项都已申报，没有漏填。
                  </div>
                )}
              </Reveal>

              <Reveal variant="fade-up" className="card">
                <div className="card-title">七项明细</div>
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>项目</th>
                      <th>依据</th>
                      <th className="num">年扣除</th>
                      <th>状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    {check.items.map((item) => (
                      <tr key={item.code}>
                        <td>{item.name}</td>
                        <td className="muted">{item.basis}</td>
                        <td className="num">{yuan(item.annual)}</td>
                        <td>
                          <span className={item.declared ? "badge good" : "badge bad"}>
                            {item.declared ? "已报" : "未报"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Reveal>
            </>
          ) : (
            <div className="card"><div className="empty">加载中…</div></div>
          )}

          {pension ? (
            <Reveal variant="fade-up" className="card">
              <div className="card-title">
                个人养老金测算
                <small>上限 {yuan(pension.cap)}/年</small>
              </div>
              <div className="grid grid-3">
                <Metric label="已缴存" value={yuan(pension.deposit)} />
                <Metric label="当年省税" value={yuan(pension.saved_tax)} tone="good" />
                <Metric label="扣 3% 后净收益" value={yuan(pension.net_benefit)} tone="good" />
              </div>
              <div className="callout" style={{ marginTop: 12 }}>
                若存满 {yuan(pension.if_max.deposit)}，可省税 {yuan(pension.if_max.saved_tax)}，
                净收益 {yuan(pension.if_max.net_benefit)}。{pension.note}
              </div>
            </Reveal>
          ) : null}

          <Reveal variant="fade-up" className="card">
            <div className="card-title">政策日历</div>
            <div className="timeline">
              {timeline.map((t) => (
                <div className={`timeline-row ${t.status}`} key={t.code}>
                  <div className="timeline-dot" />
                  <div className="timeline-body">
                    <div className="timeline-title">
                      {t.title}
                      <span className="timeline-window">{t.window}</span>
                    </div>
                    <div className="timeline-meta">
                      {t.status === "open"
                        ? `进行中，还剩 ${t.days_left} 天`
                        : t.status === "upcoming"
                          ? `${t.start_date} 开始`
                          : "今年已结束"}
                    </div>
                    <div className="timeline-note">{t.consequence}</div>
                  </div>
                </div>
              ))}
            </div>
          </Reveal>
        </div>
      </div>

      <Stagger step={70} variant="fade-up" className="grid grid-3" >
        <div className="card">
          <div className="metric-label">你的数据存在哪</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.7 }}>
            只存本机 SQLite，按用户 ID 隔离，不与其他账号共享，也不上传第三方。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">计算依据</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.7 }}>
            个税法与专项附加扣除暂行办法；规则库版本 2026.12.1，每条带文号与核验日期。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">边界</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.7 }}>
            只做测算与提醒，不替代申报；最终以个税 App 与主管税务机关口径为准。
          </div>
        </div>
      </Stagger>
    </>
  );
}
