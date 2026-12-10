import { useEffect, useState, lazy, Suspense } from "react";
import { ApiError, api, getToken, setToken } from "./api";
import { emptyProfile, isProfileFilled, type Meta, type Profile } from "./types";
import { ScrollProgressBar } from "./motion";
import { VALID_PAGES, type PageKey } from "./data/nav";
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
import Sidebar from "./components/Sidebar";
import PolicyDetail from "./pages/PolicyDetail";
import Report from "./pages/Report";
import Household from "./pages/Household";
import AuditChain from "./pages/AuditChain";

/** 官网单独分包：访问工作台的用户不必下载官网的 gsap/lenis。 */
const LazyPortalPage = lazy(() => import("./portal/PortalPage"));
/** 管理后台单独分包：普通用户完全不下载后台代码。 */
const LazyAdminPage = lazy(() => import("./pages/Admin"));

export type AuthUser = { id: string; username: string; display_name: string };

/** 登录态缓存：链路抖动时先用它把界面撑起来，不必对着 boot 屏干等。 */
const USER_CACHE_KEY = "tca_user";

function initialPage(): PageKey {
  const p = new URLSearchParams(window.location.search).get("page");
  return VALID_PAGES.includes(p as PageKey) ? (p as PageKey) : "dashboard";
}

/** 折叠状态跨刷新保留：用户折叠一次通常是想一直折叠。 */
function initialCollapsed(): boolean {
  try {
    return localStorage.getItem("tca_sidebar_collapsed") === "1";
  } catch {
    return false;
  }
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
  const [collapsed, setCollapsed] = useState(initialCollapsed);
  const [navOpen, setNavOpen] = useState(false);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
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
    try {
      localStorage.setItem("tca_sidebar_collapsed", collapsed ? "1" : "0");
    } catch {
      /* 隐私模式下 localStorage 可能不可写 */
    }
  }, [collapsed]);

  useEffect(() => {
    if (!getToken()) {
      setBooting(false);
      return;
    }
    // 先用缓存的用户信息渲染：链路抖动时不该让用户对着 boot 屏干等二十秒
    const cached = localStorage.getItem(USER_CACHE_KEY);
    if (cached) {
      try {
        setUser(JSON.parse(cached) as AuthUser);
        setBooting(false);
      } catch {
        /* 缓存坏了当没有，等真实校验结果 */
      }
    }
    api
      .me()
      .then((u) => {
        setUser(u);
        localStorage.setItem(USER_CACHE_KEY, JSON.stringify(u));
      })
      .catch((e) => {
        // 只有"凭证确实无效"才登出。
        // 原实现是任何失败都 setToken("") —— 于是 /me 超时也会把已登录的用户踢回登录页，
        // 再登录又超时，形成"永远登不进去"的循环。
        const status = e instanceof ApiError ? e.status : 0;
        if (status === 401) {
          setToken("");
          localStorage.removeItem(USER_CACHE_KEY);
          setUser(null);
        }
      })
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
    localStorage.removeItem(USER_CACHE_KEY);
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

  // /admin 是独立入口：不经过普通用户登录态、不渲染官网/工作台。
  if (window.location.pathname.replace(/\/+$/, "") === "/admin") {
    return (
      <Suspense fallback={<div className="admin-boot" aria-hidden="true" />}>
        <LazyAdminPage />
      </Suspense>
    );
  }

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

  // 官网入口：
  // - 显式 ?view=portal 任何时候可看（登录用户也能回官网）
  // - 匿名访客落在根路径（没有 page 参数）→ 先看官网，而不是直接砸登录页
  const urlParams = new URLSearchParams(window.location.search);
  const portalRequested = urlParams.get("view") === "portal";
  if (portalRequested || (!user && !urlParams.get("page"))) {
    return (
      <Suspense fallback={<div className="portal-boot" aria-hidden="true" />}>
        <LazyPortalPage authenticated={Boolean(user)} />
      </Suspense>
    );
  }

  if (!user) {
    return (
      <div className="gate">
        <Login
          onDone={(u) => {
            // 登录响应里已经带了 user，直接用；再发一次 /me 等于多赌一次跨境链路
            setUser(u);
            localStorage.setItem(USER_CACHE_KEY, JSON.stringify(u));
          }}
        />
      </div>
    );
  }

  return (
    <div className="shell">
      <ScrollProgressBar />

      <Sidebar
        page={page}
        onNavigate={(key) => navigate(key)}
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed((v) => !v)}
        mobileOpen={navOpen}
        onOpenMobile={() => setNavOpen(true)}
        onCloseMobile={() => setNavOpen(false)}
        user={user}
        onLogout={doLogout}
        meta={meta}
      />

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
          {page === "audit" && <AuditChain />}
          {page === "econ" && <EconLab />}
          {page === "household" && <Household />}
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
