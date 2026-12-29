/**
 * 顶部导航：品牌 + 章节锚点 + 进入平台按钮。
 * 移动端收进抽屉（ESC 关闭），行为与主应用侧边栏同一套约定。
 */
import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { PORTAL_CHAPTERS, portalAppHref } from "../PortalPage";

export function PortalNav({
  activeChapter,
  onChapterClick,
  authenticated,
}: {
  activeChapter: number;
  onChapterClick: (index: number) => void;
  authenticated: boolean;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const frame = window.requestAnimationFrame(() => document.querySelector<HTMLElement>("#portal-navbar-menu button")?.focus());
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    const dismiss = (e: Event) => {
      if (e.target instanceof Element && !e.target.closest(".portal-navbar")) setMenuOpen(false);
    };
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("focusin", dismiss);
    const onResize = () => {
      if (window.innerWidth > 900) setMenuOpen(false);
    };
    document.addEventListener("keydown", onKeyDown);
    window.addEventListener("resize", onResize);
    return () => {
      window.cancelAnimationFrame(frame);
      document.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("resize", onResize);
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("focusin", dismiss);
      if (document.activeElement?.closest(".portal-navbar")) previousFocus?.focus();
    };
  }, [menuOpen]);

  return (
    <header className="portal-navbar">
      <div className="portal-navbar__bar">
        <a
          className="portal-brand"
          href="#hero"
          aria-label="税无遗策，回到顶部"
          onClick={(e) => {
            e.preventDefault();
            onChapterClick(0);
            setMenuOpen(false);
          }}
        >
          <img src="/logo.svg?v=ce1" alt="" className="portal-brand__img" />
          <span className="portal-brand__name">税无遗策</span>
        </a>

        <nav
          id="portal-navbar-menu"
          className={`portal-navbar__nav${menuOpen ? " is-open" : ""}`}
          aria-label="官网章节"
        >
          {PORTAL_CHAPTERS.map((chapter, index) => (
            <button
              key={chapter.id}
              type="button"
              className={index === activeChapter ? "is-active" : ""}
              aria-label={`前往${chapter.label}`}
              aria-current={index === activeChapter ? "location" : undefined}
              onClick={() => {
                onChapterClick(index);
                setMenuOpen(false);
              }}
            >
              {chapter.label}
            </button>
          ))}
          <a className="desk-nav-link" href="/?page=daily">财税日报</a>
          <a href="/?page=forum">同业社区</a>
        </nav>

        <div className="portal-navbar__actions">
          <a
            href={portalAppHref(authenticated)}
            className="portal-button portal-button--nav"
            aria-label={authenticated ? "回到工作台" : "进入平台"}
          >
            <span>{authenticated ? "回到工作台" : "进入平台"}</span>
            <ArrowUpRight size={15} strokeWidth={1.8} aria-hidden="true" />
          </a>
          <button
            type="button"
            ref={menuRef}
            className="portal-menu-toggle"
            aria-label={menuOpen ? "关闭章节导航" : "展开章节导航"}
            aria-expanded={menuOpen}
            aria-controls="portal-navbar-menu"
            onClick={() => setMenuOpen((v) => !v)}
          >
            {menuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          </button>
        </div>
      </div>
    </header>
  );
}
