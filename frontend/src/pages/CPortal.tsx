import NewsIndex from "../components/NewsIndex";
import { useCallback, useRef, useEffect, useState } from "react";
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
import { Reveal, Stagger } from "../motion";

import { UserRound, Coins, Mail, CircleCheck, FilePenLine } from "lucide-react";
import Engraving from "../components/Engraving";

const SECTIONS = [
  { label: "扣除与测算", icon: UserRound },
  { label: "问答积分", icon: Coins },
  { label: "邮箱设置", icon: Mail },
];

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

  const [section, setSection] = useState(0);
  const [emailMounted, setEmailMounted] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [ready, setReady] = useState(false);
  const [pointsError, setPointsError] = useState("");
  const version = useRef(0);

  const refreshPoints = useCallback(async () => {
    setPointsError("");
    try { setPoints(await api.qaPoints()); }
    catch (e) { setPointsError(errText(e)); }
  }, []);

  const loadAll = useCallback(async () => {
    const id = ++version.current;
    setError("");
    try {
      const [p, d, c, pen, t] = await Promise.all([
        api.cProfile(), api.declarations(), api.deductionCheck(), api.pension(), api.timeline(),
      ]);
      if (version.current !== id) return;
      setProfile(p);
      setDeclared(d.codes);
      setCheck(c);
      setPension(pen);
      setTimeline(t);
      setReady(true);
      setDirty(false);
      return true;
    } catch (e) {
      if (id === version.current) setError(errText(e));
      return false;
    }
  }, []);

  useEffect(() => {
    void loadAll();
    void refreshPoints();
    return () => { version.current++; };
  }, [loadAll, refreshPoints]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = true; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const claimPoints = async () => {
    setClaimingPoints(true);
    setPointsError("");
    try {
      const res = await api.qaClaimPoints();
      setPoints(res);
    } catch (e) {
      setPointsError(errText(e));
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
      if (await loadAll()) setSavedAt(new Date().toLocaleTimeString("zh-CN"));
      else setError("资料已提交，暂时无法读取最新结果。请稍后重试。");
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
      <header className="personal-hero">
        <Engraving/>
        <div>
          <span>个人工作台</span>
          <h1>你好，{displayName}</h1>
          <p>核对专项附加扣除，查看养老金测算与办税日历。</p>
        </div>
        <div className="profile-status">{dirty ? <FilePenLine/> : <CircleCheck/>}
          {dirty ? "修改待保存" : savedAt ? "已保存 " + savedAt : ready ? "档案已载入" : error ? "读取失败" : "正在读取档案"}
        </div>
      </header>
      <NewsIndex mode="personal"/>
      <nav className="account-switch" aria-label="个人工作台功能">
        {SECTIONS.map(({label, icon: Icon}, index) => (
          <button key={label} type="button" aria-pressed={index === section} onClick={() => { setSection(index); if (index === 2) setEmailMounted(true); }}>
            <Icon size={17}/>{label}{index === 1 && points && <small>{points.balance}</small>}
          </button>
        ))}
      </nav>
      <div hidden={section !== 2}>{emailMounted && <EmailBindCard />}</div>
      <div hidden={section !== 1}>
        {pointsError && <div className="callout bad" role="alert">{pointsError}</div>}
        <PointsCard points={points} onRefresh={claimingPoints ? undefined : () => void refreshPoints()}
          onClaim={() => void claimPoints()} claiming={claimingPoints}/>
      </div>
      <div hidden={section !== 0}>
      {error && <div className="callout bad" role="alert">{error}
        {!ready && <button className="btn btn-ghost" onClick={() => void loadAll()}>重新加载</button>}
      </div>}
      <div className="grid grid-2">
        <form onSubmit={(e) => { e.preventDefault(); if (ready && !saving) void save(); }}>
        <fieldset className="card personal-form" disabled={!ready || saving} onChange={() => {setDirty(true);setSavedAt("");}}>
          <div className="card-title">收入与家庭情况<small>按年度填写，单位为元</small></div>
          <div className="form-grid">
            <label className="field">
              <span>年综合所得（元）</span>
              <input
                type="number" min={0} step="0.01" max={100000000}
                value={profile.annual_income}
                onChange={(e) => setProfile({ ...profile, annual_income: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>三险一金个人缴纳（年）</span>
              <input
                type="number" min={0} step="0.01" max={10000000}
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
                type="number" min={0} step="0.01" max={10000000}
                value={profile.medical_self_paid}
                onChange={(e) => setProfile({ ...profile, medical_self_paid: Number(e.target.value) })}
              />
            </label>
            <label className="field">
              <span>个人养老金已缴存（年，上限 12000）</span>
              <input
                type="number"
                min={0}
                max={12000} step="0.01"
                value={profile.pension_deposit}
                onChange={(e) =>
                  setProfile({ ...profile, pension_deposit: Number(e.target.value) })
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
            <button className="btn" type="submit" disabled={saving}>
              {saving ? "保存中…" : "保存并重新计算"}
            </button>
            {savedAt ? <span className="muted">已保存 {savedAt}</span> : null}
          </div>
        </fieldset>
        </form>
        <div>
          {dirty && <div className="callout warn" role="status">结果对应上次保存的资料。保存修改后将重新测算。</div>}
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
                    sub={check.missed_items.length ? check.missed_items.join("、") : "暂无差额"}
                  />
                  <Metric label="预计税额差异" value={yuan(check.lost_tax)} tone="bad" sub="按当前资料估算" />
                </div>
                {check.missed_annual > 0 ? (
                  <div className="callout warn" style={{ marginTop: 14 }}>
                    有 {check.missed_items.length} 项待核对，涉及年扣除额 {yuan(check.missed_annual)} 元。
                    请在个税 App 核实申报记录，最终金额以汇算结果为准。
                  </div>
                ) : (
                  <div className="callout good" style={{ marginTop: 14 }}>
                    {check.items.length ? "按已保存的资料，暂未发现漏报项目。" : "请先填写收入与家庭情况，保存后核对适用的扣除项目。"}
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
                    {!check.items.length && <tr><td className="muted" colSpan={4}>当前资料下暂无适用项目</td></tr>}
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
            <div className="card"><div className="empty">{error ? "暂时无法显示结果" : "正在读取档案…"}</div></div>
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
            个人资料和申报记录保存在平台服务器，按登录账号分别读取。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">计算依据</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.7 }}>
            查看七项明细，核对各项扣除的计算依据及申报状态。
          </div>
        </div>
        <div className="card">
          <div className="metric-label">边界</div>
          <div className="metric-sub" style={{ marginTop: 6, lineHeight: 1.7 }}>
            只做测算与提醒，不替代申报；最终以个税 App 与主管税务机关口径为准。
          </div>
        </div>
      </Stagger>
      </div>
    </>
  );
}
