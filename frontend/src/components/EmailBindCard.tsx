/**
 * 邮箱绑定卡。
 *
 * 放在个人工作台，不塞进登录页：登录后补邮箱是低频动作，
 * 这里能明确看到「已验证 / 未绑定」，也避免登录表单过长。
 *
 * 绑定成功后邮箱可用于验证码登录与找回密码；换邮箱必须重新收码，
 * 不允许直接改字段绕过验证。
 */
import { useEffect, useState } from "react";
import { api, errText } from "../api";
import type { AuthUserDto } from "../types";

export default function EmailBindCard() {
  const [me, setMe] = useState<AuthUserDto | null>(null);
  const [editing, setEditing] = useState(false);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [countdown, setCountdown] = useState(0);
  const [sending, setSending] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    api
      .me()
      .then((u) => {
        setMe(u);
        setEditing(!u.email || !u.email_verified);
        setEmail(u.email ?? "");
      })
      .catch(() => {
        /* 工作台其他区块会暴露登录问题，这里不重复报错 */
      });
  }, []);

  useEffect(() => {
    if (countdown <= 0) return;
    const id = window.setTimeout(() => setCountdown((v) => v - 1), 1000);
    return () => window.clearTimeout(id);
  }, [countdown]);

  const sendCode = async () => {
    setError("");
    setNotice("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("请填写正确的邮箱地址");
      return;
    }
    setSending(true);
    try {
      const res = await api.sendBindEmail(email.trim());
      setCountdown(res.resend_after || 60);
      if (res.dev_code) {
        setNotice(`本地调试模式：验证码 ${res.dev_code}`);
      } else {
        setNotice("验证码已发送，请查收邮件（含垃圾箱）");
      }
    } catch (e) {
      setError(errText(e));
    } finally {
      setSending(false);
    }
  };

  const bind = async () => {
    setError("");
    setNotice("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("请填写正确的邮箱地址");
      return;
    }
    if (code.trim().length < 4) {
      setError("请填写邮箱验证码");
      return;
    }
    setSaving(true);
    try {
      const res = await api.bindEmail(email.trim(), code.trim());
      setMe((prev) => ({ ...(prev ?? { id: "", username: "", display_name: "" }), email: res.email, email_verified: true }));
      setEditing(false);
      setCode("");
      setNotice("邮箱已验证，可用于验证码登录与找回密码");
    } catch (e) {
      setError(errText(e));
    } finally {
      setSaving(false);
    }
  };

  const verified = Boolean(me?.email && me.email_verified);

  return (
    <div className="card email-bind">
      <div className="card-title">
        邮箱
        {verified ? <span className="badge good">已验证</span> : null}
        <small>用于验证码登录与找回密码</small>
      </div>

      {verified && !editing ? (
        <div className="email-bind-row">
          <div>
            <strong>{me?.email}</strong>
            <div className="muted" style={{ marginTop: 4 }}>
              已可用于邮箱验证码登录；找回密码后旧会话会全部退出。
            </div>
          </div>
          <button className="btn-ghost" onClick={() => { setEditing(true); setNotice(""); setError(""); }}>
            更换邮箱
          </button>
        </div>
      ) : (
        <>
          <div className="email-bind-row">
            <div className="muted">
              {me?.email
                ? `当前邮箱 ${me.email} 尚未验证；重新收码验证后才生效。`
                : "尚未绑定邮箱。绑定后可用邮箱登录，忘记密码也能自助重置。"}
            </div>
          </div>

          <div className="form-grid" style={{ marginTop: 10 }}>
            <label className="field">
              <span>邮箱地址</span>
              <input
                value={email}
                onChange={(e) => setEmail(e.target.value.trim())}
                placeholder="name@example.com"
                inputMode="email"
                autoComplete="email"
              />
            </label>
            <label className="field">
              <span>邮箱验证码</span>
              <div className="code-row">
                <input
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="6 位数字"
                  inputMode="numeric"
                  onKeyDown={(e) => e.key === "Enter" && bind()}
                />
                <button
                  className="btn-ghost code-btn"
                  onClick={sendCode}
                  disabled={sending || countdown > 0}
                >
                  {sending ? "发送中…" : countdown > 0 ? `${countdown} 秒后重发` : "获取验证码"}
                </button>
              </div>
            </label>
          </div>

          {notice ? <div className="callout good" style={{ marginTop: 10 }}>{notice}</div> : null}
          {error ? <div className="callout bad" style={{ marginTop: 10 }}>{error}</div> : null}

          <div className="btn-row" style={{ marginTop: 10 }}>
            <button className="btn" onClick={bind} disabled={saving}>
              {saving ? "验证中…" : "验证并绑定"}
            </button>
            {verified ? (
              <button
                className="btn-ghost"
                onClick={() => { setEditing(false); setCode(""); setError(""); setNotice(""); }}
              >
                取消
              </button>
            ) : null}
          </div>
        </>
      )}
    </div>
  );
}
