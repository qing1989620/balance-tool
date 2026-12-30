import {AccountDialog,type Account} from "./components/Account";
import {desk} from "./api";
import { useCallback, useEffect, useState, lazy, Suspense } from "react";
import { TOKEN_KEY, api, getToken, setToken } from "./api";
import { emptyProfile, isProfileFilled, type Meta, type Profile } from "./types";
import { ScrollProgressBar } from "./motion";
import { pageLabel, VALID_PAGES, type PageKey } from "./data/nav";
import ProfileGate from "./components/ProfileGate";
import Disclaimer from "./components/Disclaimer";
import StackCarousel from "./components/StackCarousel";
import Sidebar from "./components/Sidebar";
const Dashboard = lazy(() => import("./pages/Dashboard"));
const CreditCheck = lazy(() => import("./pages/CreditCheck"));
const RefundCalc = lazy(() => import("./pages/RefundCalc"));
const Decision = lazy(() => import("./pages/Decision"));
const PolicyQA = lazy(() => import("./pages/PolicyQA"));
const PolicyGallery = lazy(() => import("./pages/PolicyGallery"));
const PolicyTimeline = lazy(() => import("./pages/PolicyTimeline"));
const PolicyGraph = lazy(() => import("./pages/PolicyGraph"));
const Reports = lazy(() => import("./pages/Reports"));
const ModelLab = lazy(() => import("./pages/ModelLab"));
const EconLab = lazy(() => import("./pages/EconLab"));
const Daily = lazy(() => import("./pages/Daily"));
const Forum = lazy(() => import("./pages/Forum"));
const Login = lazy(() => import("./pages/Login"));
const CPortal = lazy(() => import("./pages/CPortal"));
const PolicyDetail = lazy(() => import("./pages/PolicyDetail"));
const Report = lazy(() => import("./pages/Report"));
const Household = lazy(() => import("./pages/Household"));
const AuditChain = lazy(() => import("./pages/AuditChain"));

/** 官网单独分包：访问工作台的用户不必下载官网的 gsap/lenis。 */
const LazyPortalPage = lazy(() => import("./portal/PortalPage"));
/** 管理后台单独分包：普通用户完全不下载后台代码。 */
const LazyAdminPage = lazy(() => import("./pages/Admin"));

export type AuthUser = { id: string; username: string; display_name: string };

/** 仅在服务端确认身份后同步账号信息。 */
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

function pending() {
  return <div className="route-loading" role="status"><img src="/logo.svg?v=ce1" alt="" />正在加载…</div>;
}

export default function App() {
  if (window.location.pathname.replace(/\/+$/, "") === "/admin") {
    return <Suspense fallback={pending()}><LazyAdminPage /></Suspense>;
  }
  return <Workspace />;
}

function readProfile(id: string): Profile {
  try {
    const item = JSON.parse(localStorage.getItem("tca_profile_" + id) || "null");
    if (item && typeof item.name === "string" && Array.isArray(item.deductions))
      return { ...emptyProfile(), ...item };
  } catch { /* 无法读取时使用空档案 */ }
  return emptyProfile();
}

function Workspace() {
  const [search, setSearch] = useState(window.location.search);
  const requested = initialPage();
  const [expired, setExpired] = useState(false);
  const [storageError, setStorageError] = useState(false);
  const [profile, setProfile] = useState<Profile>(emptyProfile());
  const [collapsed, setCollapsed] = useState(initialCollapsed);
  const [navOpen, setNavOpen] = useState(false);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [account,setAccount]=useState<Account>();
  const [editing,setEditing]=useState(false);
  const refreshAccount=useCallback(()=>{
    const token=getToken();
    if(token)void desk<Account>("/community/me").then(info=>{if(token===getToken())setAccount(info)}).catch(()=>{});
  },[]);
  useEffect(()=>{if(user)refreshAccount()},[user?.id,refreshAccount]);
  const [booting, setBooting] = useState(true);
  const page = user && requested === "login" ? "cportal" : requested;
  const closeMenu = useCallback(() => setNavOpen(false), []);

  const session = (u: AuthUser | null) => {
    setUser(u);setAccount(undefined);setEditing(false);
    setProfile(u ? readProfile(u.id) : emptyProfile());
    setStorageError(false);
    setNavOpen(false);
    setBooting(false);
    if (u) localStorage.setItem(USER_CACHE_KEY, JSON.stringify(u));
    else localStorage.removeItem(USER_CACHE_KEY);
  };

  const changeProfile = (value: Profile) => {
    if (!user) return;
    setProfile(value);
    try {
      localStorage.setItem("tca_profile_" + user.id, JSON.stringify(value));
      setStorageError(false);
    } catch { setStorageError(true); }
  };

  useEffect(() => {
    if (user) api.meta().then(setMeta).catch(() => setMeta(null));
  }, [user]);

  useEffect(() => {
    try { localStorage.setItem("tca_sidebar_collapsed", collapsed ? "1" : "0"); }
    catch { /* 隐私模式 */ }
  }, [collapsed]);

  useEffect(() => {
    const pop = () => {
      setSearch(location.search);
      setNavOpen(false);
    };
    const expire = () => {
      setToken("");
      session(null);
      setExpired(true);
    };
    const sync = (e: StorageEvent) => {
      if (e.key === TOKEN_KEY || e.key === null) {
        session(null);
        setBooting(true);
        window.setTimeout(() => location.reload(), 0);
      }
    };
    window.addEventListener("popstate", pop);
    window.addEventListener("storage", sync);
    window.addEventListener("tca:expired", expire);
    let active = true;
    const token = getToken();
    if (!token) setBooting(false);
    else api.me().then(u => {
      if (active && token === getToken()) session(u);
    }).catch(() => {
      if (!active || token !== getToken()) return;
      // 临时断网时保留会话，不能用未经核实的缓存账号展示档案。
      setBooting(false);
    });
    return () => {
      active = false;
      window.removeEventListener("popstate", pop);
      window.removeEventListener("storage", sync);
      window.removeEventListener("tca:expired", expire);
    };
  }, []);

  const navigate = (next: PageKey, params?: Record<string, string>, replace = false) => {
    const url = new URL(location.href);
    url.hash = "";
    for (const key of ["view","id","demo","source","day","thread","ask","member"]) url.searchParams.delete(key);
    url.searchParams.set("page", next);
    if (params) Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v));
    if (url.href !== location.href) {
      if (replace) history.replaceState(null, "", url);
      else history.pushState(null, "", url);
    }
    setSearch(url.search);
    setNavOpen(false);
    document.body.scrollTop = document.documentElement.scrollTop = 0;
  };

  const urlParams = new URLSearchParams(search);
  const portalRequested = urlParams.get("view") === "portal";
  const policyId = urlParams.get("id") ?? "";
  useEffect(() => {
    if (booting || portalRequested || (!user && !urlParams.get("page"))) return;
    if (user && requested === "login") navigate("cportal", undefined, true);
    document.title = (user || page === "daily" ? pageLabel(page) : "登录") + " · 税无遗策";
  }, [search, user, booting, page, requested, portalRequested]);

  const needProfile = !isProfileFilled(profile);
  const doLogout = () => {
    void api.logout().catch(() => {});
    setToken("");
    session(null);
    setExpired(false);
    navigate("login", undefined, true);
  };

  if (booting) {
    return (
      <div className="boot-screen">
        <img src="/logo.svg?v=ce1" alt="税无遗策" className="boot-logo" />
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

  if (portalRequested || (!expired && !user && !urlParams.get("page"))) {
    return (
      <Suspense fallback={pending()}>
        <LazyPortalPage authenticated={Boolean(user)} />
      </Suspense>
    );
  }

  if (!user && page === "daily") return <Suspense fallback={pending()}><Daily guest /></Suspense>;
  if (!user) {
    return (
      <div className="gate">
        {expired && <div className="expired-note" role="alert">登录已过期，请重新登录后继续。</div>}
        <Suspense fallback={pending()}><Login
          onDone={(u) => {
            // 登录响应里已经带了 user，直接用；再发一次 /me 等于多赌一次跨境链路
            setExpired(false);
            session(u);
          }}
        /></Suspense>
      </div>
    );
  }

  if(page==="qa")return <Suspense fallback={pending()}><PolicyQA key={user.id} profile={needProfile?undefined:profile} displayName={user.display_name||user.username} back={()=>navigate("cportal")}/></Suspense>;

  return (
    <div className="shell">
      <ScrollProgressBar />

      {editing&&<AccountDialog initial={account} close={()=>setEditing(false)} save={info=>{
        setAccount(info);const updated={...user,display_name:info.name};setUser(updated);
        try{localStorage.setItem(USER_CACHE_KEY,JSON.stringify(updated))}catch{/* optional */}
      }}/>}
      <Sidebar
        page={page}
        onNavigate={(key) => navigate(key)}
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed((v) => !v)}
        mobileOpen={navOpen}
        onOpenMobile={() => setNavOpen(true)}
        onCloseMobile={closeMenu}
        user={user}
        account={account}
        editAccount={()=>{closeMenu();setEditing(true)}}
        onLogout={doLogout}
        meta={meta}
      />

      {new URLSearchParams(window.location.search).get("probe") === "1" && <OverflowProbe />}

      <main className="main" key={user.id + page + policyId}>
        <div className="page-enter">
          {storageError && <div className="callout bad" role="alert">无法在此浏览器保存档案，刷新前请备份数据。</div>}
          <Suspense fallback={pending()}>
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
                <CreditCheck profile={profile} onChange={changeProfile} />
              ))}
            {page === "refund" &&
              (needProfile ? (
                <ProfileGate onFill={() => navigate("decision")} />
              ) : (
                <RefundCalc profile={profile} onChange={changeProfile} />
              ))}
            {page === "decision" && <Decision profile={profile} onChange={changeProfile} />}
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
            {page === "daily" && <Daily />}
            {page === "forum" && <Forum me={account} edit={()=>setEditing(true)} refresh={refreshAccount}/>}

            {page === "cportal" && <CPortal displayName={user.display_name} />}

            {page === "dashboard" && <StackCarousel onOpen={(id) => navigate("policy", { id })} />}
          </Suspense>
          {/* 免责声明与数字同屏：判断资格、算金额的页面最容易被截屏转发 */}
          {page !== "forum" && page !== "daily" && <Disclaimer />}
        </div>
      </main>
    </div>
  );
}
