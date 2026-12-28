/**
 * 侧边栏导航数据。
 *
 * 单独抽出来而不是写在 App.tsx 里：导航结构是"信息架构"，会被
 * 面包屑、标题、权限判断多处引用；写在组件里迟早被复制成两份。
 *
 * 图标用语义图标而不是汉字首字：折叠态只显示图标时，
 * 「政」「政」「政」这种首字完全无法区分是哪一页。
 */
import {
  Newspaper, MessagesSquare,
  BarChart3,
  BookOpen,
  CalendarClock,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  GitBranch,
  LayoutDashboard,
  MessageSquareText,
  Network,
  Receipt,
  Scale,
  ShieldCheck,
  UserCheck,
  Users,
  type LucideIcon,
} from "lucide-react";

export type PageKey =
  | "daily" | "forum" | "dashboard" | "gallery" | "timeline" | "graph" | "models" | "credit" | "refund"
  | "decision" | "qa" | "cportal" | "household" | "audit" | "login" | "econ"
  | "policy" | "report" | "reports";

export interface NavItem {
  key: PageKey;
  label: string;
  icon: LucideIcon;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    title: "个人",
    items: [
      { key: "cportal", label: "我的工作台", icon: UserCheck },
      { key: "daily", label: "财税日报", icon: Newspaper },
      { key: "forum", label: "同业社区", icon: MessagesSquare },
      { key: "household", label: "家庭联合优化", icon: Users },
    ],
  },
  {
    title: "机构",
    items: [
      { key: "dashboard", label: "总览", icon: LayoutDashboard },
      { key: "gallery", label: "政策长廊", icon: BookOpen },
      { key: "timeline", label: "政策时间线", icon: CalendarClock },
      { key: "graph", label: "政策图谱", icon: Network },
      { key: "decision", label: "联合决策", icon: GitBranch },
    ],
  },
  {
    title: "分析",
    items: [
      { key: "models", label: "模型工作台", icon: FlaskConical },
      { key: "audit", label: "审计证据链", icon: ShieldCheck },
      { key: "econ", label: "经济学工作台", icon: BarChart3 },
      { key: "credit", label: "信用体检", icon: Scale },
      { key: "refund", label: "退税测算", icon: Receipt },
    ],
  },
  {
    title: "输出",
    items: [
      { key: "report", label: "综合报告", icon: FileText },
      { key: "reports", label: "月度报表", icon: FileSpreadsheet },
      { key: "qa", label: "政策问答", icon: MessageSquareText },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items);

export const VALID_PAGES: PageKey[] = [
  ...NAV_ITEMS.map((i) => i.key),
  "policy",
  "login",
];

/** 页面标题：侧栏里没有的页面（政策解读详情、登录）单独兜底。 */
export function pageLabel(key: PageKey): string {
  if (key === "policy") return "政策解读";
  if (key === "login") return "登录";
  return NAV_ITEMS.find((i) => i.key === key)?.label ?? "税无遗策";
}

/** 未登录时点「我的工作台」要先去登录。 */
export function requiresLogin(key: PageKey): boolean {
  return key === "cportal" || key === "household";
}
