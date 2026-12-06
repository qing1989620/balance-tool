/**
 * 右侧章节导轨：当前位置 + 点击跳章。
 * 桌面显示；窄屏隐藏（顶部导航已有章节）。
 */
import { PORTAL_CHAPTERS } from "../PortalPage";

export function ChapterRail({
  activeChapter,
  onChapterClick,
}: {
  activeChapter: number;
  onChapterClick: (index: number) => void;
}) {
  return (
    <nav className="portal-rail" aria-label="章节导轨">
      {PORTAL_CHAPTERS.map((chapter, index) => (
        <button
          key={chapter.id}
          type="button"
          className={`portal-rail__dot${index === activeChapter ? " is-active" : ""}`}
          aria-label={chapter.label}
          aria-current={index === activeChapter ? "location" : undefined}
          onClick={() => onChapterClick(index)}
        >
          <span className="portal-rail__tip">{chapter.label}</span>
        </button>
      ))}
    </nav>
  );
}
