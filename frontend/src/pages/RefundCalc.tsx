import { CaseSummary } from "../components/CaseSummary";
import { useEffect, useRef, useState } from "react";
import { errText, runFull } from "../api";
import type { CreditResult, Profile, RefundResult } from "../types";
import { ProfileForm } from "../components/ProfileForm";
import { Metric, yuan } from "../components/Field";
import {
  AnimatedNumber,
  HorizontalScroll,
  ImageSequence,
  Reveal,
  ScrambleText,
  SplitText,
  Stagger,
} from "../motion";

const TIERS = [
  { name: "制造业", ratio: "全额", note: "可按月申请全额退还期末留抵" },
  { name: "科研技术服务业", ratio: "全额", note: "同属四个重点行业" },
  { name: "软件和信息技术", ratio: "全额", note: "同属四个重点行业" },
  { name: "生态保护和环境治理", ratio: "全额", note: "同属四个重点行业" },
  { name: "房地产开发经营", ratio: "60%", note: "仅退 2019-03-31 后新增留抵的 60%" },
  { name: "其他行业", ratio: "60% / 30%", note: "1 亿元以内 60%，超出部分 30%" },
];

export default function RefundCalc({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (p: Profile) => void;
}) {
  const [refund, setRefund] = useState<RefundResult | null>(null);
  const [credit, setCredit] = useState<CreditResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const revision = useRef(0);
  const update = (next: Profile) => {
    revision.current++;
    setRefund(null); setCredit(null);
    setLoading(false);

    setError("");
    onChange(next);
  };
  const run = async () => {
    const id = ++revision.current;
    setRefund(null); setCredit(null);
    setLoading(true);
    setError("");
    try {
      const full = await runFull(profile);
      if (id !== revision.current) return;
      setCredit(full.credit);
      setRefund(full.refund);
    } catch (e) {
      if (id === revision.current) setError(errText(e));
    } finally {
      if (id === revision.current) setLoading(false);
    }
  };

  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("demo") === "1") {
      void run();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <>
      <div className="page-head">
        <SplitText as="h1" text="留抵退税测算" step={52} />
        <Reveal variant="blur" delay={200} as="p">
          先校验五项资格（信用等级、骗税记录、偷税处罚次数、即征即退、50 万门槛），
          再按行业分档计算可退金额，逐项给出计算轨迹。
        </Reveal>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-title">企业数据</div>
          <ProfileForm profile={profile} onChange={update} />
          <div className="btn-row">
            <button className="btn" onClick={run} disabled={loading}>
              {loading ? "测算中…" : "开始测算"}
            </button>
          </div>
          {error ? <div className="callout bad" style={{ marginTop: 12 }}>{error}</div> : null}
        </div>

        <div>
          {refund ? (
            <>
              <div className="card">
                <div className="card-title">
                  测算结果
                  <small>信用等级 {credit?.grade}</small>
                </div>
                <div className="grid grid-2">
                  <Metric
                    label="可退税额"
                    value={<AnimatedNumber value={refund.refundable_amount} format={yuan} />}
                    tone={refund.eligible ? "good" : "bad"}
                    sub={refund.eligible ? "资格通过" : <ScrambleText text="存在阻断项" speed={42} />}
                  />
                  <Metric label="行业分档" value={refund.industry_tier.split("，")[0]} sub="按行业确定比例" />
                </div>
                <div className="callout" style={{ marginTop: 14 }}>
                  {refund.tier_description}
                </div>
              </div>

              <div className="card">
                <div className="card-title">五项资格校验</div>
                <table className="tbl">
                  <thead>
                    <tr>
                      <th>校验项</th>
                      <th>条件</th>
                      <th>结果</th>
                    </tr>
                  </thead>
                  <tbody>
                    {refund.eligibility.map((e) => (
                      <tr key={e.id}>
                        <td>{e.name}</td>
                        <td className="muted">{e.condition}</td>
                        <td>
                          <span className={e.passed ? "badge good" : "badge bad"}>
                            {e.passed ? "通过" : "不通过"}
                          </span>
                          <div className="muted" style={{ marginTop: 4 }}>{e.detail}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="card">
                <div className="card-title">计算轨迹</div>
                {refund.trace_steps?.length ? (
                  <div className="trace">
                    {refund.trace_steps.map((step, i) => (
                      <div className="trace-row" key={i} style={{ alignItems: "flex-start", gap: 10 }}>
                        <span style={{ flex: "0 0 132px" }}>
                          <strong>{step.label}</strong>
                        </span>
                        <span style={{ flex: "0 0 82px", fontVariantNumeric: "tabular-nums" }}>
                          {String(step.value)}
                        </span>
                        <span className="muted" style={{ flex: 1 }}>
                          {step.formula}
                          {step.clause ? ` · ${step.clause}` : ""}
                          {step.rule_version ? ` · 规则 ${step.rule_version}` : ""}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : refund.eligible ? (
                  <div className="trace">
                    {refund.calculation_trace.map((t, i) => (
                      <div className="trace-row" key={i}>
                        <span>{t}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="callout warn">资格校验未通过，不进入金额计算环节。</div>
                )}
                {refund.assumptions.length > 0 ? (
                  <div className="callout warn" style={{ marginTop: 14 }}>
                    <strong>假设条件：</strong>
                    {refund.assumptions.join("；")}
                  </div>
                ) : null}
              </div>

              <div className="card">
                <div className="card-title">政策依据</div>
                <ul style={{ margin: 0, paddingLeft: 18, color: "var(--ink-2)", fontSize: 13 }}>
                  {refund.policy_citations.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            </>
          ) : (
            <CaseSummary profile={profile} action="开始测算" loading={loading} />
          )}
        </div>
      </div>

      <Reveal variant="fade" className="story-intro">
        <div className="story-kicker">规则入库</div>
        <div className="story-heading">政策不是一段文字，而是逐格拆开的要素</div>
        <p className="muted" style={{ maxWidth: 620 }}>
          滚动查看：每个格子代表一条可执行规则，包含文号、条款、适用主体、行业、地区与生效区间。
          规则库的价值不在"存了多少文件"，而在"拆出了多少条能被程序使用的要素"。
        </p>
      </Reveal>

      <Stagger step={90} variant="fade-up" className="grid grid-2">
        <ImageSequence />
        <div className="card">
          <div className="card-title">要素拆解清单</div>
          <table className="tbl">
            <thead>
              <tr>
                <th>要素</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              <tr><td>文号与条款</td><td className="muted">每条规则必须能回溯到原文位置</td></tr>
              <tr><td>适用主体</td><td className="muted">企业 / 个体工商户 / 分支机构</td></tr>
              <tr><td>行业归属</td><td className="muted">决定退税比例与全额/分档</td></tr>
              <tr><td>地区口径</td><td className="muted">省市细则差异，首期限定 1–2 省</td></tr>
              <tr><td>生效与废止</td><td className="muted">以废止日为时效锚点</td></tr>
              <tr><td>计算口径</td><td className="muted">公式、比例、门槛、例外</td></tr>
            </tbody>
          </table>
        </div>
      </Stagger>

      <Reveal variant="fade" className="story-intro">
        <div className="story-kicker">行业分档</div>
        <div className="story-heading">同样的留抵，不同行业退的钱不一样</div>
        <p className="muted" style={{ maxWidth: 640 }}>
          左右拖动或滚动查看六类分档。行业归属按销售额占比超过 50% 判定，
          多元化集团需要按业务口径分别测算。
        </p>
      </Reveal>

      <HorizontalScroll className="tier-scroll">
        {TIERS.map((t) => (
          <div className="tier-card" key={t.name}>
            <div className="tier-ratio">{t.ratio}</div>
            <div className="tier-name">{t.name}</div>
            <div className="tier-note">{t.note}</div>
          </div>
        ))}
      </HorizontalScroll>
    </>
  );
}
