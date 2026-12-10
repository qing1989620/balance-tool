/**
 * 验证码发送按钮。
 *
 * 统一手机号 / 邮箱 / 绑定邮箱三处：胶囊底、lucide 的 Send 图标、
 * 与 `.btn` 同高（42px），避免只剩 `.btn-ghost` 时退化成浏览器原生方框按钮。
 */
import { Send } from "lucide-react";

export default function CodeSendButton({
  sending,
  countdown,
  onClick,
}: {
  sending: boolean;
  countdown: number;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className="btn btn-ghost code-btn"
      onClick={onClick}
      disabled={sending || countdown > 0}
    >
      <Send size={14} strokeWidth={1.8} aria-hidden="true" />
      {sending ? "发送中…" : countdown > 0 ? `${countdown} 秒后重发` : "获取验证码"}
    </button>
  );
}
