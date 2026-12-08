/**
 * 扫描录入入口卡。
 *
 * 原来这里只是一行文字链接（"有报表/发票照片？上传自动识别 →"），埋在一堆字段中间
 * 基本没人注意。改成一张横跨表单的独立卡片：图标 + 主标题 + 一句说明 + 胶囊按钮，
 * 虚线边呼应"拖放上传"的隐喻，点击整卡展开识别面板。
 */
export default function ScanEntryCard({
  open,
  onToggle,
}: {
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <div
      className={`scan-entry${open ? " is-open" : ""}`}
      role="button"
      tabIndex={0}
      aria-expanded={open}
      aria-label="扫描录入：上传报表或发票照片自动识别"
      onClick={onToggle}
      onKeyDown={(e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          onToggle();
        }
      }}
    >
      <span className="scan-ico" aria-hidden="true">
        <svg
          width="21"
          height="21"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M3 8V5a2 2 0 0 1 2-2h3" />
          <path d="M16 3h3a2 2 0 0 1 2 2v3" />
          <path d="M21 16v3a2 2 0 0 1-2 2h-3" />
          <path d="M8 21H5a2 2 0 0 1-2-2v-3" />
          <path d="M3 12h18" />
        </svg>
      </span>

      <span className="scan-main">
        <strong>扫描录入</strong>
        <em>有报表/发票照片？上传自动识别，逐项确认后才写入档案。</em>
      </span>

      <span className="scan-cta">{open ? "收起" : "上传照片"}</span>
    </div>
  );
}
