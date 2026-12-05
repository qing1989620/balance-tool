/**
 * 综合报告。
 *
 * 一份可直接打印/存档的纸面材料：信用健康表 → 政策匹配 → 退税测算 → 修复路径。
 * 数字全部来自后端引擎，本页只做排版；口径提示与免责声明固定出现在首尾，
 * 避免"截图传出去只剩一个金额、没有上下文"。
 *
 * 导出方式用浏览器打印（window.print + @media print），不引第三方 PDF 库：
 * 少一个依赖，也避免中文在 canvas 生成 PDF 时字体缺字。
 */
import { useEffect, useMemo, useState } from "react";
import { api, errText } from "../api";
import type { FullResult, ImpactResult, MaterialsCheck, Profile } from "../types";
import { yuan, wan } from "../components/Field";
import { POLICIES } from "../data/policies";
import { regionOf } from "../data/regions";

interface RepairInfo {
  before_score: number;
  before_grade: string;
  after_score: number;
  restored_points: number;
  rule: string;
  ratio: number;
  note: string;
}

const REPORT_DATE = new Date();

export default function Report({
  profile,
  displayName,
}: {
  profile: Profile;
  displayName: string;
}) {
  const [data, setData] = useState<FullResult | null>(null);
  const [impact, setImpact] = useState<ImpactResult | null>(null);
  const [repair, setRepair] = useState<RepairInfo | null>(null);
  const [materials, setMaterials] = useState<MaterialsCheck | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    setError("");
    api.materials(profile).then((m) => alive && setMaterials(m)).catch(() => alive && setMaterials(null));
    Promise.all([api.full(profile), api.impact(profile)])
      .then(([full, imp]) => {
        if (!alive) return;
        setData(full);
        setImpact(imp);
        const ids = full.credit.deduction_details.map((d) => d.item_id);
        if (ids.length > 0) {
          return api.repairPreview(profile, ids, 3).then((r) => alive && setRepair(r));
        }
        return undefined;
      })
      .catch((e) => alive && setError(errText(e)));
    return () => {
      alive = false;
    };
  }, [profile]);

  // 政策匹配：按行业与当前资格做"能享 / 不满足"两类，不做超出现有数据的推断
  const matched = useMemo(() => {
    if (!data) return [] as { title: string; docNo: string; state: string; note: string }[];
    const rows = [
      {
        title: "增值税期末留抵退税分档",
        docNo: "财政部 税务总局公告 2025 年第 7 号",
        state: data.refund.eligible ? "预计符合" : "不符合",
        note: data.refund.eligible
          ? `按${data.refund.industry_tier}口径，预计可退 ${wan(data.refund.refundable_amount)}`
          : data.refund.blocked_reasons[0] ?? "",
      },
      {
        title: "纳税缴费信用管理（A/B 级相关权益）",
        docNo: "国家税务总局公告 2025 年第 12 号",
        state: data.credit.grade === "A" || data.credit.grade === "B" ? "预计符合" : "不符合",
        note: `当前推演等级 ${data.credit.grade}，A/B 级是留抵退税的前置条件`,
      },
    ];
    return rows;
  }, [data]);

  const relatedPolicies = useMemo(
    () => POLICIES.filter((p) => p.audience === "b").slice(0, 4),
    []
  );

  if (error) {
    return <div className="callout bad">报告生成失败：{error}</div>;
  }
  if (!data) {
    return (
      <div className="card">
        <span className="loading">
          <span className="dot" />
          <span className="dot" />
          <span className="dot" />
          正在生成报告
        </span>
      </div>
    );
  }

  return (
    <div className="report-page">
      <div className="report-toolbar no-print">
        <div>
          <strong>综合报告</strong>
          <span className="muted">
            {" "}
            共 4 部分 · 生成于 {REPORT_DATE.toLocaleString("zh-CN")}
          </span>
        </div>
        <div className="report-toolbar-actions">
          <button className="btn" onClick={() => window.print()}>
            打印 / 导出 PDF
          </button>
          <span className="muted report-tip">在打印对话框里选择「另存为 PDF」即可存档</span>
        </div>
      </div>

      <article className="report-sheet">
        <header className="report-head">
          <div>
            <div className="report-brand">税无遗策 · 政策适配与利益推演</div>
            <h1>企业政策适配综合报告</h1>
            <div className="report-sub">
              {profile.name || "未填写企业名称"} · {profile.industry} · 生成于{" "}
              {REPORT_DATE.toLocaleDateString("zh-CN")}
              {displayName ? ` · 账号 ${displayName}` : ""}
            </div>
          </div>
          <div className="report-seal">
            <span>参考信息</span>
            <span className="report-seal-sub">非官方结论</span>
          </div>
        </header>

        <div className="report-disclaimer">
          本报告由确定性规则引擎按现行公开政策推算，<strong>属于参考信息，不代表税务机关的最终认定</strong>。
          报告中所有金额、等级、时间均为<strong>预计/估算</strong>结果，实际结果以主管部门审核为准。
        </div>

        {/* 一、信用健康表 */}
        <section className="report-section">
          <h2>一、信用健康表</h2>
          <div className="report-kv">
            <div><span>起评分</span><strong>{data.credit.start_score}</strong></div>
            <div><span>累计扣分</span><strong>{data.credit.total_deduction}</strong></div>
            <div><span>预计得分</span><strong>{data.credit.final_score}</strong></div>
            <div><span>预计等级</span><strong>{data.credit.grade}</strong></div>
          </div>

          {data.credit.deduction_details.length === 0 ? (
            <p className="report-empty">未记录任何扣分项。</p>
          ) : (
            <table className="tbl report-tbl">
              <thead>
                <tr>
                  <th>扣分项</th>
                  <th className="num">月数/次数</th>
                  <th className="num">扣分</th>
                  <th>依据条款</th>
                </tr>
              </thead>
              <tbody>
                {data.credit.deduction_details.map((d) => (
                  <tr key={d.item_id}>
                    <td>{d.name}</td>
                    <td className="num">{d.months > 0 ? `${d.months} 个月` : `${d.times} 次`}</td>
                    <td className="num">{d.points}</td>
                    <td className="muted">{d.clause}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}

          {data.credit.blocks_a.length > 0 ? (
            <p className="report-note">
              存在不得评为 A 级的情形：{data.credit.blocks_a.join("；")}。
            </p>
          ) : null}
        </section>

        {/* 二、政策匹配结果 */}
        <section className="report-section">
          <h2>二、政策匹配结果</h2>
          <table className="tbl report-tbl">
            <thead>
              <tr>
                <th>政策</th>
                <th>文号</th>
                <th>匹配状态</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              {matched.map((m) => (
                <tr key={m.title}>
                  <td>{m.title}</td>
                  <td className="muted">{m.docNo}</td>
                  <td>
                    <span className={m.state === "不符合" ? "badge bad" : "badge good"}>{m.state}</span>
                  </td>
                  <td className="muted">{m.note}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="report-note">
            平台目前入库 {POLICIES.length} 条政策，仅覆盖全国口径；所在地区的地方专项政策尚未采集，
            不做推测。相关条目：
            {relatedPolicies.map((p) => `《${p.title}》(${regionOf(p.id)})`).join("、")}。
          </p>
        </section>

        {/* 三、退税与福利测算 */}
        <section className="report-section">
          <h2>三、退税与福利测算</h2>
          <div className="report-kv">
            <div><span>行业分档</span><strong>{data.refund.industry_tier}</strong></div>
            <div><span>预计可退税额</span><strong>{yuan(data.refund.refundable_amount)} 元</strong></div>
            <div><span>资格校验</span><strong>{data.refund.eligible ? "通过" : "未通过"}</strong></div>
            <div><span>预计福利损失</span><strong>{yuan(impact?.total_estimated_loss ?? 0)} 元</strong></div>
          </div>

          <h3 className="report-h3">资格校验明细</h3>
          <table className="tbl report-tbl">
            <thead>
              <tr><th>条件</th><th>要求</th><th>当前</th><th>结果</th></tr>
            </thead>
            <tbody>
              {data.refund.eligibility.map((e) => (
                <tr key={e.id}>
                  <td>{e.name}</td>
                  <td className="muted">{e.condition}</td>
                  <td className="muted">{e.detail}</td>
                  <td>
                    <span className={e.passed ? "badge good" : "badge bad"}>{e.passed ? "满足" : "不满足"}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {impact && impact.items.length > 0 ? (
            <>
              <h3 className="report-h3">扣分项的预计福利影响</h3>
              <table className="tbl report-tbl">
                <thead>
                  <tr>
                    <th>扣分项</th>
                    <th className="num">扣分</th>
                    <th>等级变化</th>
                    <th className="num">预计影响退税额</th>
                  </tr>
                </thead>
                <tbody>
                  {impact.items.map((i) => (
                    <tr key={i.item_id}>
                      <td>{i.name}</td>
                      <td className="num">{i.points}</td>
                      <td className={i.grade_dropped ? "" : "muted"}>
                        {i.grade_without} → {i.grade_with}
                        {i.grade_dropped ? "（跨档）" : "（未跨档）"}
                      </td>
                      <td className="num">{i.refund_delta > 0 ? wan(i.refund_delta) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="report-note">
                说明：单项影响按"仅移除该项、其他不变"估算；多项同时修复的效果不等于单项之和（存在门槛跃迁）。
                只量化了留抵退税，社保欠缴连带影响的发票额度、银税互动贷款未计入。
              </p>
            </>
          ) : null}
        </section>

        {/* 四、备查材料与办理流程 */}
        <section className="report-section">
          <h2>四、备查材料与办理流程</h2>
          {materials ? (
            <>
              {materials.gaps.length > 0 ? (
                <>
                  <h3 className="report-h3">当前不满足的资格条件与需补正材料</h3>
                  <table className="tbl report-tbl">
                    <thead>
                      <tr><th>条件</th><th>当前情况</th><th>需要补正</th></tr>
                    </thead>
                    <tbody>
                      {materials.gaps.map((g) => (
                        <tr key={g.condition_id}>
                          <td>{g.condition}</td>
                          <td className="muted">{g.current}</td>
                          <td>
                            {g.need_materials.map((m) => m.name).join("；") || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              ) : (
                <p className="report-empty">当前五项资格均满足，按下列清单准备申报材料即可。</p>
              )}

              {materials.applicable.map((set) => (
                <div className="report-material" key={set.key}>
                  <h3 className="report-h3">
                    {set.title}
                    <span className="badge">{set.priority === "high" ? "优先准备" : "常规准备"}</span>
                  </h3>
                  <p className="report-note">{set.reason}</p>
                  <table className="tbl report-tbl">
                    <thead>
                      <tr><th>备查材料</th><th>为什么需要</th><th>依据</th></tr>
                    </thead>
                    <tbody>
                      {set.materials.map((m) => (
                        <tr key={m.id}>
                          <td>{m.name}</td>
                          <td className="muted">{m.why}</td>
                          <td className="muted">{m.basis}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <ol className="report-steps">
                    {set.steps.map((st) => (
                      <li key={st}><span>{st}</span></li>
                    ))}
                  </ol>
                </div>
              ))}

              <p className="report-note">
                {materials.note} 当前清单状态：<strong>{materials.review_status}</strong>
                （{materials.verified_by}）。
              </p>
            </>
          ) : (
            <p className="report-empty">材料清单加载中…</p>
          )}
        </section>

        {/* 五、修复路径 */}
        <section className="report-section">
          <h2>五、信用修复路径（预计）</h2>
          {repair ? (
            <>
              <div className="report-kv">
                <div><span>修复前</span><strong>{repair.before_score} 分 / {repair.before_grade} 级</strong></div>
                <div><span>修复后（预计）</span><strong>{repair.after_score} 分</strong></div>
                <div><span>预计恢复分值</span><strong>{repair.restored_points} 分</strong></div>
                <div><span>适用修复比例</span><strong>{Math.round(repair.ratio * 100)}%</strong></div>
              </div>
              <ol className="report-steps">
                <li>
                  <strong>立即纠正扣分事项</strong>
                  <span>{repair.rule}。先做能 100% 修复的，再做比例较低的。</span>
                </li>
                <li>
                  <strong>补缴并留存凭证</strong>
                  <span>社保欠费、欠缴税款优先清缴——它们卡的是资格，不只是分数。</span>
                </li>
                <li>
                  <strong>跨档后再申请退税</strong>
                  <span>若修复后仍不足 70 分，需靠连续守信加分逐月累积，跨档当天即为最优申请时点。</span>
                </li>
              </ol>
              <p className="report-note">
                {repair.note} 实际恢复情况可能受审核结果、纠正时间认定等因素影响，此处为<strong>预计</strong>值。
              </p>
            </>
          ) : (
            <p className="report-empty">当前没有扣分项，无需修复路径。</p>
          )}

          <h3 className="report-h3">三条路径对比（预计净现金流）</h3>
          <table className="tbl report-tbl">
            <thead>
              <tr>
                <th>路径</th>
                <th className="num">投入</th>
                <th className="num">可退</th>
                <th className="num">净现金流</th>
                <th className="num">预计天数</th>
                <th>可行性</th>
              </tr>
            </thead>
            <tbody>
              {data.decision.paths.map((p) => (
                <tr key={p.id} className={p.id === data.decision.recommended_path_id ? "report-reco" : ""}>
                  <td>
                    {p.name}
                    {p.id === data.decision.recommended_path_id ? <span className="badge good">推荐</span> : null}
                  </td>
                  <td className="num">{yuan(p.cost)}</td>
                  <td className="num">{yuan(p.refund)}</td>
                  <td className="num">{yuan(p.net_cash)}</td>
                  <td className="num">{p.timeline_days}</td>
                  <td>{p.feasible ? "可行" : "不可行"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <footer className="report-foot">
          <div className="report-foot-line">
            计算链路：credit → refund → decision，规则库版本 v2026.11.1（人工核验 2026-11-30），
            Trace ID <span className="mono">{data.trace.trace_id}</span>。
          </div>
          <div className="report-foot-line">
            本报告为参考信息，<strong>不代表官方最终结果</strong>；资格判断、金额测算与恢复时间均为预计值，
            最终以相关主管部门的审核为准。平台不采集、不存储真实涉税数据。
          </div>
        </footer>
      </article>
    </div>
  );
}
