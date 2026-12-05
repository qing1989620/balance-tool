import { useEffect, useState } from "react";
import { api, getToken, setToken } from "./api";
import { emptyProfile, isProfileFilled, type Meta, type Profile } from "./types";
import { ScrollProgressBar, ShimmerText, Stagger } from "./motion";
import Dashboard from "./pages/Dashboard";
import CreditCheck from "./pages/CreditCheck";
import RefundCalc from "./pages/RefundCalc";
import Decision from "./pages/Decision";
import PolicyQA from "./pages/PolicyQA";
import PolicyGallery from "./pages/PolicyGallery";
import PolicyTimeline from "./pages/PolicyTimeline";
import PolicyGraph from "./pages/PolicyGraph";
import Reports from "./pages/Reports";
import ModelLab from "./pages/ModelLab";
import EconLab from "./pages/EconLab";
import Login from "./pages/Login";
import CPortal from "./pages/CPortal";
import ProfileGate from "./components/ProfileGate";
import Disclaimer from "./components/Disclaimer";
import StackCarousel from "./components/StackCarousel";
import PolicyDetail from "./pages/PolicyDetail";
import Report from "./pages/Report";

type PageKey =
  | "dashboard" | "gallery" | "timeline" | "graph" | "models" | "credit" | "refund"
  | "decision" | "qa" | "cportal" | "login" | "econ" | "policy" | "report" | "reports";

const NAV_GROUPS: { title: string; items: { key: PageKey; label: string }[] }[] = [
  {
    title: "个人",
    items: [
      { key: "cportal", label: "我的工作台" },
    ],
  },
  {
    title: "机构",
    items: [
      { key: "dashboard", label: "总览" },
      { key: "gallery", label: "政策长廊" },
      { key: "timeline", label: "政策时间线" },
      { key: "graph", label: "政策图谱" },
      { key: "decision", label: "联合决策" },
    ],
  },
  {
    title: "分析",
    items: [
      { key: "models", label: "模型工作台" },
      { key: "econ", label: "经济学工作台" },
      { key: "credit", label: "信用体检" },
      { key: "refund", label: "退税测算" },
    ],
  },
  {
    title: "输出",
    items: [
      { key: "report", label: "综合报告" },
      { key: "reports", label: "月度报表" },
      { key: "qa", label: "政策问答" },
    ],
  },
];

const VALID_PAGES: PageKey[] = [
  "dashboard", "gallery", "timeline", "graph", "models", "econ", "policy", "credit",
  "refund", "decision", "qa", "cportal", "login", "report", "reports",
];

function initialPage(): PageKey {
  const p = new URLSearchParams(window.location.search).get("page");
  return VALID_PAGES.includes(p as PageKey) ? (p as PageKey) : "dashboard";
}

function PanelIcon({ open }: { open: boolean }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="4" width="18" height="16" rx="3" />
      <path d="M9 4v16" />
      {open ? <path d="M15 9l-2.5 3L15 15" /> : <path d="M13 9l2.5 3L13 15" />}
    </svg>
  );
}

/** 开发用：?probe=1 时列出所有超出视口的元素，用于定位横向溢出。 */
function OverflowProbe() {
  const [info, setInfo] = useState("");
  useEffect(() => {
    const timer = window.setTimeout(() => {
      const vw = document.documentElement.clientWidth;
      const lines = [`vw=${vw}  scrollW=${document.documentElement.scrollWidth}`];
      const seen = new Set<string>();
      document.querySelectorAll<HTMLElement>("*").forEach((el) => {
        const r = el.getBoundingClientRect();
        if (r.right > vw + 1 && r.width > 0) {
          const key = `${el.tagName}.${el.className}`;
          if (seen.has(key)) return;
          seen.add(key);
          lines.push(
            `${el.tagName}.${String(el.className).slice(0, 46)} L${Math.round(r.left)} R${Math.round(r.right)} W${Math.round(r.width)}`
          );
        }
      });
      setInfo(lines.slice(0, 22).join("\n"));
    }, 900);
    return () => window.clearTimeout(timer);
  }, []);
  return (
    <pre
      style={{
        position: "fixed",
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 9999,
        margin: 0,
        padding: "10px 12px",
        background: "#fff",
        borderTop: "1px solid #ddd",
        fontSize: 10,
        lineHeight: 1.5,
        maxHeight: 340,
        overflow: "auto",
        whiteSpace: "pre-wrap",
      }}
    >
      {info}
    </pre>
  );
}

export default function App() {
  const [page, setPage] = useState<PageKey>(initialPage);
  const [profile, setProfile] = useState<Profile>(emptyProfile());
  const [collapsed, setCollapsed] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [user, setUser] = useState<{ id: string; username: string; display_name: string } | null>(null);
  const [booting, setBooting] = useState(true);

  // 档案按用户隔离存在本地：刷新不丢，换账号不串
  useEffect(() => {
    if (!user) return;
    const raw = localStorage.getItem(`tca_profile_${user.id}`);
    if (!raw) {
      setProfile(emptyProfile());
      return;
    }
    try {
      setProfile({ ...emptyProfile(), ...(JSON.parse(raw) as Profile) });
    } catch {
      setProfile(emptyProfile());
    }
  }, [user?.id]);

  useEffect(() => {
    if (!user) return;
    localStorage.setItem(`tca_profile_${user.id}`, JSON.stringify(profile));
  }, [profile, user?.id]);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setMeta(null));
  }, []);

  useEffect(() => {
    if (!getToken()) {
      setBooting(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => setToken(""))
      .finally(() => setBooting(false));
  }, []);

  const needProfile = !isProfileFilled(profile);

  const doLogout = async () => {
    try {
      await api.logout();
    } catch {
      /* 忽略：令牌可能已过期 */
    }
    setToken("");
    setUser(null);
    navigate("dashboard");
  };

  const navigate = (next: PageKey, params?: Record<string, string>) => {
    setPage(next);
    setNavOpen(false);
    const url = new URL(window.location.href);
    url.searchParams.set("page", next);
    if (params) {
      Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
    } else {
      url.searchParams.delete("id");
    }
    window.history.replaceState(null, "", url);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const policyId = new URLSearchParams(window.location.search).get("id") ?? "";

  if (booting) {
    return (
      <div className="boot-screen">
        <img src="/logo.svg" alt="税无遗策" className="boot-logo" />
        <span className="loading">
          <span className="dot" />
          <span className="dot" />
          <span className="dot" />
          正在验证登录状态
        </span>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="gate">
        <Login
          onDone={() => {
            api
              .me()
              .then(setUser)
              .catch(() => setToken(""));
          }}
        />
      </div>
    );
  }

  const currentLabel =
    page === "policy"
      ? "政策解读"
      : NAV_GROUPS.flatMap((g) => g.items).find((i) => i.key === page)?.label ?? "税无遗策";

  return (
    <div className={`shell${navOpen ? " nav-open" : ""}`}>
      <ScrollProgressBar />

      {/* 移动端顶栏：桌面端由 CSS 隐藏 */}
      <header className="mobile-bar">
        <button
          className="mobile-menu"
          onClick={() => setNavOpen((v) => !v)}
          aria-label={navOpen ? "关闭菜单" : "打开菜单"}
          aria-expanded={navOpen}
        >
          <span />
          <span />
          <span />
        </button>
        <img src="/logo.svg" alt="" className="mobile-logo" />
        <span className="mobile-title">{currentLabel}</span>
      </header>
      <div className="nav-backdrop" onClick={() => setNavOpen(false)} aria-hidden="true" />
      <aside className={`sidebar${collapsed ? " collapsed" : ""}`}>
        <div className="brand">
          <img src="/logo.svg" alt="税无遗策" className="brand-logo" />
          <div className="brand-text">
            <strong>
              <ShimmerText>税无遗策</ShimmerText>
            </strong>
            <span>政策适配与利益推演</span>
          </div>
          <button
            className="collapse-btn"
            onClick={() => setCollapsed((v) => !v)}
            aria-label={collapsed ? "展开侧边栏" : "折叠侧边栏"}
            title={collapsed ? "展开侧边栏" : "折叠侧边栏"}
          >
            <PanelIcon open={!collapsed} />
          </button>
        </div>

        <nav className="nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <div className="nav-group-title">{group.title}</div>
              <Stagger step={40} variant="fade">
                {group.items.map((n) => (
                  <button
                    key={n.key}
                    className={`nav-item${page === n.key ? " active" : ""}`}
                    onClick={() => navigate(n.key === "cportal" && !user ? "login" : n.key)}
                    title={collapsed ? n.label : undefined}
                  >
                    <span className="nav-initial">{n.label.slice(0, 1)}</span>
                    <span className="nav-label">{n.label}</span>
                  </button>
                ))}
              </Stagger>
            </div>
          ))}
        </nav>

        {!collapsed && (
          <div className="side-user">
            {user ? (
              <>
                <div className="user-line">
                  <span className="user-avatar">{user.display_name.slice(0, 1)}</span>
                  <span className="user-name">{user.display_name}</span>
                </div>
                <button className="user-action" onClick={doLogout}>退出登录</button>
              </>
            ) : (
              <button className="user-action primary" onClick={() => navigate("login")}>
                登录 / 注册
              </button>
            )}
          </div>
        )}

        {!collapsed && (
          <div className="side-foot">
            <div
              className={`llm-state${
                !meta?.llm.ready ? "" : meta.llm.reachable === false ? " warn" : " on"
              }`}
              title={
                meta?.llm.ready
                  ? meta.llm.reachable === false
                    ? "已配置密钥，但探测失败，问答会降级为检索结果"
                    : meta.llm.reachable
                      ? `已连通，超时 ${meta.llm.timeout ?? 45}s`
                      : "已配置密钥，尚未做连通性探测"
                  : "未配置模型，问答走离线检索"
              }
            >
              <span className="llm-dot" />
              {!meta?.llm.ready
                ? "离线模式 · 未接模型"
                : meta.llm.reachable === false
                  ? `${meta.llm.model} 连接异常`
                  : meta.llm.reachable
                    ? `${meta.llm.model} 已连通`
                    : `${meta.llm.model} 已配置`}
            </div>
            <div className="rule-ver">规则库 v{meta?.rule_set_version ?? "2026.11.1"}</div>
            全部数值由确定性引擎计算，输出仅供专业复核
          </div>
        )}
      </aside>

      {new URLSearchParams(window.location.search).get("probe") === "1" && <OverflowProbe />}

      <main className="main" key={page}>
        <div className="page-enter">
          {page === "dashboard" && (
            <StackCarousel onOpen={(id) => navigate("policy", { id })} />
          )}
          {page === "policy" && (
            <PolicyDetail
              id={policyId}
              onBack={() => navigate("gallery")}
              onNavigate={(p) => navigate(p)}
            />
          )}
          {page === "dashboard" &&
            (needProfile ? (
              <ProfileGate onFill={() => navigate("decision")} />
            ) : (
              <Dashboard profile={profile} onNavigate={navigate} />
            ))}
          {page === "gallery" && <PolicyGallery />}
          {page === "timeline" && <PolicyTimeline />}
          {page === "graph" && <PolicyGraph />}
          {page === "models" && <ModelLab profile={profile} />}
          {page === "econ" && <EconLab />}
          {page === "credit" &&
            (needProfile ? (
              <ProfileGate onFill={() => navigate("decision")} />
            ) : (
              <CreditCheck profile={profile} onChange={setProfile} />
            ))}
          {page === "refund" &&
            (needProfile ? (
              <ProfileGate onFill={() => navigate("decision")} />
            ) : (
              <RefundCalc profile={profile} onChange={setProfile} />
            ))}
          {page === "decision" && <Decision profile={profile} onChange={setProfile} />}
          {page === "report" &&
            (needProfile ? (
              <ProfileGate onFill={() => navigate("decision")} />
            ) : (
              <Report profile={profile} displayName={user.display_name} />
            ))}
          {page === "reports" &&
            (needProfile ? (
              <ProfileGate onFill={() => navigate("decision")} />
            ) : (
              <Reports profile={profile} />
            ))}
          {page === "qa" && <PolicyQA />}
          {page === "login" && <CPortal displayName={user.display_name} />}
          {page === "cportal" && <CPortal displayName={user.display_name} />}

          {/* 免责声明与数字同屏：判断资格、算金额的页面最容易被截屏转发 */}
          <Disclaimer />
        </div>
      </main>
    </div>
  );
}
