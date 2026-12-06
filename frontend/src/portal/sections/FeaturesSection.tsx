/**
 * 平台能力：六个真实功能入口。
 * 卡片按交错节奏显现；"对应页面"写的是主应用里真实存在的页面名。
 */
import {
  CalendarClock,
  GitBranch,
  Network,
  Receipt,
  ScanLine,
  Scale,
} from "lucide-react";

const FEATURES = [
  {
    icon: Scale,
    name: "信用体检",
    desc: "按起评分与扣分指标逐项推演等级，每一项扣分都带条款出处；C 级会直接触发退税资格归零预警。",
    page: "信用体检",
  },
  {
    icon: Receipt,
    name: "退税测算",
    desc: "按四行业全额、房地产 60%、其他行业 1 亿分档三档口径计算可退金额，进项构成比例单独列出。",
    page: "退税测算",
  },
  {
    icon: GitBranch,
    name: "修复路径模拟",
    desc: "先补缴还是先申请？三条路径的成本、可退税额、净现金流与所需天数并排对比，标出推荐路径。",
    page: "联合决策",
  },
  {
    icon: CalendarClock,
    name: "政策时间线",
    desc: "生效、失效、申报窗口排成一条轴，90 天内到期的高亮提醒；每天自动抓原文，有变化就报警。",
    page: "政策时间线",
  },
  {
    icon: Network,
    name: "政策图谱",
    desc: "权益、规则、政策三层连线，能看到「你关心的权益」背后是哪几条规则在支撑、还缺哪条。",
    page: "政策图谱",
  },
  {
    icon: ScanLine,
    name: "扫描录入",
    desc: "报表/发票照片上传后 OCR 识别成字段建议，保留原文片段，逐项确认后才写入档案。",
    page: "资料录入",
  },
] as const;

export function FeaturesSection() {
  return (
    <section className="portal-section portal-features" id="features">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">平台能力</p>
        <h2 className="portal-display">
          六个模块，一条链路：<em>从规则到钱</em>
        </h2>
        <p className="portal-section-sub">
          全部数值由确定性引擎计算，模型只负责解释——算术不经过大模型。
        </p>
      </header>

      <div className="portal-feature-grid">
        {FEATURES.map((f) => {
          const Icon = f.icon;
          return (
            <article className="portal-feature portal-reveal" key={f.name}>
              <span className="portal-feature__icon">
                <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
              </span>
              <h3>{f.name}</h3>
              <p>{f.desc}</p>
              <span className="portal-feature__page">对应页面 · {f.page}</span>
            </article>
          );
        })}
      </div>
    </section>
  );
}
