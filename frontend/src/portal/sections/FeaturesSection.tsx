/**
 * 平台能力：六个真实功能入口。
 * 卡片按交错节奏显现；"对应页面"写的是主应用里真实存在的页面名。
 */
import {
  ArrowUpRight,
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
    desc: "核对起评分、扣分记录和限制条件，查看分数变化对应的政策条款。",
    page: "信用体检", route: "credit",
  },
  {
    icon: Receipt,
    name: "退税测算",
    desc: "核对申请资格、行业和进项构成比例，查看各项数据如何影响预计可退金额。",
    page: "退税测算", route: "refund",
  },
  {
    icon: GitBranch,
    name: "修复路径模拟",
    desc: "先补缴还是先申请？三条路径的成本、可退税额、净现金流与所需天数并排对比，标出推荐路径。",
    page: "联合决策", route: "decision",
  },
  {
    icon: CalendarClock,
    name: "政策时间线",
    desc: "按时间查看政策效力、申报窗口和即将到期的事项。",
    page: "政策时间线", route: "timeline",
  },
  {
    icon: Network,
    name: "政策图谱",
    desc: "从一项权益出发，沿着规则找到相应条款及政策文件。",
    page: "政策图谱", route: "graph",
  },
  {
    icon: ScanLine,
    name: "扫描录入",
    desc: "报表/发票照片上传后 OCR 识别成字段建议，保留原文片段，逐项确认后才写入档案。",
    page: "联合决策", route: "decision",
  },
] as const;

export function FeaturesSection() {
  return (
    <section className="portal-section portal-features" id="features">
      <header className="portal-section-head portal-reveal">
        <p className="portal-kicker">平台能力</p>
        <h2 className="portal-display">
          从政策条款到<em>退税测算</em>
        </h2>
        <p className="portal-section-sub">
          选择一项任务，登录后进入对应功能。
        </p>
      </header>

      <div className="portal-feature-grid">
        {FEATURES.map((f) => {
          const Icon = f.icon;
          return (
            <a href={`/?page=${f.route}`} className="portal-feature portal-reveal" key={f.name}>
              <span className="portal-feature__icon">
                <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
              </span>
              <h3>{f.name}</h3>
              <p>{f.desc}</p>
              <span className="portal-feature__page">进入{f.page}<ArrowUpRight size={15}/></span>
            </a>
          );
        })}
      </div>
    </section>
  );
}
