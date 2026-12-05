import { useState } from "react";
import { ApiError, api, errText, setToken } from "../api";
import { Reveal, SplitText } from "../motion";

type Mode = "login" | "register";

export default function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setError("");
    if (!username.trim() || !password) {
      setError("请填写用户名和密码");
      return;
    }
    if (mode === "register" && password.length < 8) {
      setError("密码至少 8 位，且需包含字母和数字");
      return;
    }
    setLoading(true);
    try {
      const res =
        mode === "login"
          ? await api.login(username.trim(), password)
          : await api.register(username.trim(), password, displayName.trim());
      setToken(res.token);
      onDone();
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      if (mode === "register" && (status === 0 || status === 502 || status === 503 || status === 504)) {
        setError("提交时网络中断，无法确认是否注册成功。请先试着登录；若提示账号不存在，再重新注册。");
      } else {
        setError(errText(e));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-split">
      <aside className="login-visual">
        <div className="login-visual-inner">
          <div className="login-brand">
            <img src="/logo.svg" alt="税无遗策" className="login-brand-logo" />
            <div>
              <div className="login-brand-name">税无遗策</div>
              <div className="login-brand-sub">政策适配与利益推演平台</div>
            </div>
          </div>

          <h2 className="login-claim">
            把政策
            <br />
            算清楚
          </h2>
          <p className="login-claim-sub">
            不是告诉你有哪些政策，
            <br />
            而是算清楚你能拿多少、什么时候办、漏了会损失什么。
          </p>

          <div className="login-facts">
            <div>
              <strong>29</strong>
              <span>份政策原文入库</span>
            </div>
            <div>
              <strong>882</strong>
              <span>条可计算要素</span>
            </div>
            <div>
              <strong>3</strong>
              <span>个确定性模型</span>
            </div>
          </div>

          <div className="login-visual-foot">
            数据仅存本机 · 数值全部由确定性引擎计算 · 模型只负责解释
          </div>
        </div>
      </aside>

      <main className="login-panel">
        <div className="login-card">
          <div className="login-head">
            <SplitText as="h1" text={mode === "login" ? "登录" : "注册"} step={70} />
            <Reveal variant="blur" delay={160} as="p">
              {mode === "login" ? "登录后进入你的个人政策工作台" : "创建账号，数据只属于你自己"}
            </Reveal>
          </div>

          <div className="login-form">
            <label className="field">
              <span>用户名</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="字母开头，3–32 位"
                autoComplete="username"
              />
            </label>

            {mode === "register" && (
              <label className="field">
                <span>显示名称（可选）</span>
                <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="怎么称呼你" />
              </label>
            )}

            <label className="field">
              <span>密码</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === "register" ? "至少 8 位，含字母和数字" : "请输入密码"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                onKeyDown={(e) => e.key === "Enter" && submit()}
              />
            </label>

            {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

            <button className="btn" onClick={submit} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
              {loading ? "处理中…" : mode === "login" ? "登录" : "注册并登录"}
            </button>

            <div className="login-switch">
              {mode === "login" ? (
                <>
                  还没有账号？
                  <button onClick={() => { setMode("register"); setError(""); }}>去注册</button>
                </>
              ) : (
                <>
                  已有账号？
                  <button onClick={() => { setMode("login"); setError(""); }}>去登录</button>
                </>
              )}
            </div>

            <div className="login-note">
              密码使用 scrypt 加盐哈希存储，服务端不保存明文；会话令牌可随时撤销。
              当前仅支持用户名 + 密码，邮箱验证与找回密码在后续版本。
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
