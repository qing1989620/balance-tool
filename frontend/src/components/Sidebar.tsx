import {Avatar,type Account} from "./Account";
/**
 * 侧边栏：桌面常驻 + 移动抽屉。
 *
 * 结构与行为参照 pfx43/zhishi-web 的 Sidebar：
 * - 导航数据来自 data/nav.ts，组件只负责渲染
 * - 折叠态只留图标，靠 title / aria-label 说明
 * - 当前项用 aria-current="page"，不只靠颜色
 * - 移动抽屉是一段真正的 dialog：ESC 关闭、打开时焦点落到关闭按钮、
 *   关闭后焦点归还给触发按钮、打开期间锁住 body 滚动
 *
 * 与参考实现的一处有意差异：那边桌面与移动各渲染一份 aside；
 * 这里共用一份、用 CSS 在窄屏改成抽屉。导航项少（15 个）时差异看不出来，
 * 但状态不会在两处走偏。
 */
import { useEffect, useRef, useState } from "react";
import { Search, Menu, PanelLeftClose, PanelLeftOpen, X } from "lucide-react";
import { NAV_GROUPS, pageLabel, requiresLogin, type PageKey } from "../data/nav";

import type { Meta } from "../types";

interface SidebarProps {
  page: PageKey;
  onNavigate: (key: PageKey) => void;
  collapsed: boolean;
  onToggleCollapsed: () => void;
  mobileOpen: boolean;
  onOpenMobile: () => void;
  onCloseMobile: () => void;
  user: { display_name: string } | null;
  account?:Account;
  editAccount:()=>void;
  onLogout: () => void;
  meta: Meta | null;
}

export default function Sidebar({
  page,
  onNavigate,
  collapsed,
  onToggleCollapsed,
  mobileOpen,
  onOpenMobile,
  onCloseMobile,
  user,
  onLogout,account,editAccount,
  meta,
}: SidebarProps) {
  const [filter, setFilter] = useState("");
  const [mobile, setMobile] = useState(() => matchMedia("(max-width: 900px)").matches);
  const compact = collapsed && !mobile;
  const groups = NAV_GROUPS.map(group => ({
    ...group, items: group.items.filter(item => (group.title + item.label).includes(filter.trim())),
  })).filter(group => group.items.length);
  useEffect(() => {
    const query = matchMedia("(max-width: 900px)");
    const change = () => {
      setMobile(query.matches);
      if (!query.matches) onCloseMobile();
    };
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, [onCloseMobile]);
  useEffect(() => {
    if (compact || !mobileOpen) setFilter("");
  }, [compact, mobileOpen]);

  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);

  // 抽屉打开期间的键盘与滚动管理
  useEffect(() => {
    if (!mobileOpen) return;

    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const frame = window.requestAnimationFrame(() => closeRef.current?.focus());
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseMobile();
      if (event.key === "Tab") {
        const focusable = Array.from(document.querySelectorAll<HTMLElement>("#app-sidebar :is(a,button,input)")).filter(el => el.offsetWidth);
        const first = focusable[0], last = focusable[focusable.length-1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    document.addEventListener("keydown", onKeyDown);

    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = prevOverflow;
      previousFocus?.focus();
    };
  }, [mobileOpen, onCloseMobile]);

  const go = (key: PageKey) => {
    setFilter("");
    onNavigate(key);
    onCloseMobile();
  };

  return (
    <>
      {/* 移动端顶栏：桌面端由 CSS 隐藏 */}
      <header className="mobile-bar">
        <button
          ref={triggerRef}
          className="mobile-menu"
          onClick={mobileOpen ? onCloseMobile : onOpenMobile}
          aria-label={mobileOpen ? "关闭菜单" : "打开菜单"}
          aria-expanded={mobileOpen}
          aria-controls="app-sidebar"
        >
          {mobileOpen ? <X className="mobile-menu-icon" strokeWidth={2} /> : <Menu className="mobile-menu-icon" strokeWidth={2} />}
        </button>
        <img src="/logo.svg?v=ce1" alt="" className="mobile-logo" />
        <span className="mobile-title">{pageLabel(page)}</span>
      </header>

      <div
        className={`nav-backdrop${mobileOpen ? " is-open" : ""}`}
        onClick={onCloseMobile}
        aria-hidden="true"
      />

      <aside
        id="app-sidebar"
        inert={mobile && !mobileOpen}
        className={`sidebar${compact ? " collapsed" : ""}${mobileOpen ? " is-open" : ""}`}
        role={mobileOpen ? "dialog" : undefined}
        aria-modal={mobileOpen ? true : undefined}
        aria-label={mobileOpen ? "主导航" : undefined}
      >
        <div className="brand">
          <a className="brand-home" href="/?view=portal" aria-label="返回官网" title="返回官网"><img src="/logo.svg?v=ce1" alt="税无遗策" className="brand-logo" /></a>
          <div className="brand-text">
            <strong>
              税无遗策
            </strong>
            <span>财税政策推演平台</span>
          </div>
          <button
            className="collapse-btn"
            onClick={onToggleCollapsed}
            aria-label={collapsed ? "展开侧边栏" : "折叠侧边栏"}
            title={collapsed ? "展开侧边栏" : "折叠侧边栏"}
          >
            {collapsed ? (
              <PanelLeftOpen className="collapse-icon" strokeWidth={2} />
            ) : (
              <PanelLeftClose className="collapse-icon" strokeWidth={2} />
            )}
          </button>
          {/* 抽屉里的关闭按钮：只在窄屏出现，焦点落点也在这里 */}
          <button
            ref={closeRef}
            className="drawer-close"
            onClick={onCloseMobile}
            aria-label="关闭导航"
          >
            <X className="drawer-close-icon" strokeWidth={2} />
          </button>
        </div>

        {!compact && <label className="nav-filter"><Search size={16}/>
          <input type="search" aria-label="查找功能" placeholder="查找功能" value={filter}
            onChange={e => setFilter(e.currentTarget.value)}
            onKeyDown={e => {
              if (e.key === "Enter" && groups.length && !e.nativeEvent.isComposing) go(groups[0].items[0].key);
              if (e.key === "Escape" && filter) { e.stopPropagation(); setFilter(""); }
            }}/>
        </label>}
        <nav className="nav" aria-label="主导航">
          {!groups.length && <p className="muted" role="status">未找到相关功能</p>}
          {groups.map((group) => (
            <div key={group.title}>
              <div className="nav-group-title">{group.title}</div>
              {/* 导航项刻意不套 Stagger：侧边栏是常驻外壳，不是内容。
                  .stagger > * 默认 opacity:0，等 IntersectionObserver 触发才显示，
                  而手机抽屉关着时整块在屏外 —— 观察器不触发，打开会看到一片空白。 */}
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = page === item.key || (page === "policy" && item.key === "gallery");
                return (
                  <button
                    key={item.key}
                    className={`nav-item${active ? " active" : ""}`}
                    onClick={() => go(requiresLogin(item.key) && !user ? "login" : item.key)}
                    title={collapsed ? item.label : undefined}
                    aria-label={collapsed ? item.label : undefined}
                    aria-current={active ? "page" : undefined}
                  >
                    <Icon className="nav-icon" strokeWidth={2} aria-hidden="true" />
                    <span className="nav-label">{item.label}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="side-user">
          {user ? (
            <>
              <button className="user-line" onClick={editAccount} title="编辑账号资料" aria-label="编辑账号资料">
                <Avatar size={32} person={account??{name:user.display_name,avatar:""}}/>
                <span className="user-name">{account?.active?account.name:user.display_name}</span>
              </button>
              <button className="user-action" onClick={onLogout}>退出登录</button>
            </>
          ) : (
            <button className="user-action primary" onClick={() => go("login")}>
              登录 / 注册
            </button>
          )}
        </div>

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
          <div className="rule-ver">规则库 v{meta?.rule_set_version ?? "—"}</div>
          测算结果仅供复核
        </div>
      </aside>
    </>
  );
}
