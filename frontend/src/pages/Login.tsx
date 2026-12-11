import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, api, errText, setToken, type RetryHook } from "../api";
import { Reveal, SplitText } from "../motion";
import DemoModal from "../components/DemoModal";
import CodeSendButton from "../components/CodeSendButton";

type Mode = "login" | "register" | "reset";
type Way = "password" | "phone" | "email";
type AuthUser = {
  id: string;
  username: string;
  display_name: string;
  email?: string | null;
  email_verified?: boolean;
};

/** 平台能力画报：让新访客在登录前就知道这里有四个东西，而不是一堆政策条文。 */
const CAPABILITIES = [
  {
    tag: "信用",
    title: "信用体检",
    desc: "起评分、扣分项、不可评 A 的情形逐条对照，输出可以自己复算的分数与等级。",
  },
  {
    tag: "退税",
    title: "留抵退税测算",
    desc: "五项资格校验 + 行业分档 + 计算轨迹，告诉你「有没有资格、大概能退多少」。",
  },
  {
    tag: "决策",
    title: "三条路对比",
    desc: "先补缴还是先申请？把每条路的成本、可退税额、净现金流摆在一起比。",
  },
  {
    tag: "个人",
    title: "个人扣除体检",
    desc: "七项专项附加扣除逐项核对，找出漏填的那几项，算清少省了多少税。",
  },
];

export default function Login({ onDone }: { onDone: (user: AuthUser) => void }) {
  const [way, setWay] = useState<Way>("password");
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [email, setEmail] = useState("");
  const [emailCode, setEmailCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [countdown, setCountdown] = useState(0);
  const [emailCountdown, setEmailCountdown] = useState(0);
  const [sending, setSending] = useState(false);
  const [emailSending, setEmailSending] = useState(false);
  const [devCode, setDevCode] = useState("");
  const [devEmailCode, setDevEmailCode] = useState("");
  const [captchaImage, setCaptchaImage] = useState("");
  const [captchaId, setCaptchaId] = useState("");
  const [captchaCode, setCaptchaCode] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [retryTip, setRetryTip] = useState("");
  const [linkBad, setLinkBad] = useState(false);
  const [checking, setChecking] = useState(false);
  const [demoOpen, setDemoOpen] = useState(
    // ?demo=1 直接展开演示：答辩现场不必先找按钮
    () => new URLSearchParams(window.location.search).get("demo") === "1"
  );
  const timer = useRef<number | null>(null);

  const onRetry: RetryHook = (attempted, total) => {
    // attempted 是已失败次数；下一次就是 attempted + 1
    setRetryTip(`连接较慢，正在重试（第 ${attempted + 1}/${total} 次）…`);
  };

  /**
   * 登录前先探一次链路。
   *
   * 页面经 Vercel 边缘反代到源站，跨境链路抖动时 POST 会挂到超时才失败，
   * 用户填完密码等 20 秒才看到"超时"。先探一次 GET /health，如果连不上就
   * 提前在表单上方提示，比事后报错有用。
   */
  const checkLink = async () => {
    setChecking(true);
    setLinkBad(false);
    try {
      await api.health();
    } catch {
      setLinkBad(true);
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    void checkLink();
    // 只在首次挂载时探一次，不做轮询：轮询会在弱网下反而加重负担
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadCaptcha = useCallback(async () => {
    try {
      const res = await api.captcha();
      setCaptchaImage(res.image);
      setCaptchaId(res.captcha_id);
      setCaptchaCode("");
    } catch {
      setCaptchaImage("");
      setCaptchaId("");
    }
  }, []);

  useEffect(() => {
    if (mode === "register") void loadCaptcha();
  }, [mode, loadCaptcha]);

  useEffect(() => {
    if (countdown <= 0) return;
    timer.current = window.setTimeout(() => setCountdown((v) => v - 1), 1000);
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [countdown]);

  useEffect(() => {
    if (emailCountdown <= 0) return;
    const id = window.setTimeout(() => setEmailCountdown((v) => v - 1), 1000);
    return () => window.clearTimeout(id);
  }, [emailCountdown]);

  const submitLogin = async () => {
    setError("");
    if (!username.trim() || !password) {
      setError("请填写账号（用户名或邮箱）和密码");
      return;
    }
    setLoading(true);
    setRetryTip("");
    try {
      const res = await api.login(username.trim(), password, onRetry);
      setToken(res.token);
      onDone(res.user);
    } catch (e) {
      setError(errText(e));
      if (e instanceof ApiError && e.status === 0) setLinkBad(true);
    } finally {
      setLoading(false);
      setRetryTip("");
    }
  };

  const submitRegister = async () => {
    setError("");
    if (!username.trim()) {
      setError("请填写用户名");
      return;
    }
    if (password.length < 8) {
      setError("密码至少 8 位，且需包含字母和数字");
      return;
    }
    if (!email.trim() || !emailCode.trim()) {
      setError("注册需要先填写邮箱并获取验证码");
      return;
    }
    if (!captchaId.trim() || !captchaCode.trim()) {
      setError("请填写图形验证码");
      return;
    }
    setLoading(true);
    setRetryTip("");
    try {
      const res = await api.register(
        username.trim(),
        password,
        displayName.trim(),
        email.trim(),
        emailCode.trim(),
        captchaId.trim(),
        captchaCode.trim()
      );
      setToken(res.token);
      onDone(res.user);
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      if (status === 0 || status === 502 || status === 503 || status === 504) {
        setError("提交时网络中断，无法确认是否注册成功。请先试着登录；若提示账号不存在，再重新注册。");
      } else {
        setError(errText(e));
        if (status === 0) setLinkBad(true);
      }
      void loadCaptcha();
    } finally {
      setLoading(false);
      setRetryTip("");
    }
  };

  const sendCode = async () => {
    setError("");
    setDevCode("");
    if (!/^1[3-9]\d{9}$/.test(phone.trim())) {
      setError("请填写正确的 11 位手机号");
      return;
    }
    setSending(true);
    try {
      const res = await api.sendSms(phone.trim());
      setCountdown(res.resend_after || 60);
      if (res.dev_code) setDevCode(res.dev_code);
    } catch (e) {
      setError(errText(e));
    } finally {
      setSending(false);
    }
  };

  const submitPhone = async () => {
    setError("");
    if (!/^1[3-9]\d{9}$/.test(phone.trim())) {
      setError("请填写正确的 11 位手机号");
      return;
    }
    if (code.trim().length < 4) {
      setError("请填写验证码");
      return;
    }
    setLoading(true);
    setRetryTip("");
    try {
      const res = await api.smsLogin(phone.trim(), code.trim(), onRetry);
      setToken(res.token);
      onDone(res.user);
    } catch (e) {
      setError(errText(e));
      if (e instanceof ApiError && e.status === 0) setLinkBad(true);
    } finally {
      setLoading(false);
      setRetryTip("");
    }
  };

  const sendEmailCode = async (purpose: "register" | "login" | "reset") => {
    setError("");
    setNotice("");
    setDevEmailCode("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("请填写正确的邮箱地址");
      return;
    }
    if (purpose === "register" && email.includes("+")) {
      setError("注册邮箱不支持使用 + 子地址，请使用主邮箱地址");
      return;
    }
    if (purpose === "register" && (!captchaId.trim() || !captchaCode.trim())) {
      setError("请填写图形验证码");
      return;
    }
    setEmailSending(true);
    try {
      const res = await api.sendEmail(email.trim(), purpose, captchaId.trim(), captchaCode.trim());
      setEmailCountdown(res.resend_after || 60);
      if (res.dev_code) setDevEmailCode(res.dev_code);
      if (purpose === "register") void loadCaptcha();
    } catch (e) {
      setError(errText(e));
      if (purpose === "register") void loadCaptcha();
    } finally {
      setEmailSending(false);
    }
  };

  const submitEmail = async () => {
    setError("");
    setNotice("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("请填写正确的邮箱地址");
      return;
    }
    if (emailCode.trim().length < 4) {
      setError("请填写邮箱验证码");
      return;
    }
    setLoading(true);
    setRetryTip("");
    try {
      const res = await api.emailLogin(email.trim(), emailCode.trim(), onRetry);
      setToken(res.token);
      onDone(res.user);
    } catch (e) {
      setError(errText(e));
      if (e instanceof ApiError && e.status === 0) setLinkBad(true);
    } finally {
      setLoading(false);
      setRetryTip("");
    }
  };

  const submitReset = async () => {
    setError("");
    setNotice("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("请填写正确的邮箱地址");
      return;
    }
    if (emailCode.trim().length < 4) {
      setError("请填写邮箱验证码");
      return;
    }
    if (newPassword.length < 8) {
      setError("新密码至少 8 位，且需包含字母和数字");
      return;
    }
    setLoading(true);
    try {
      await api.resetPassword(email.trim(), emailCode.trim(), newPassword);
      setNotice("密码已重置，旧会话已全部退出，请用新密码登录。");
      setMode("login");
      setPassword("");
      setNewPassword("");
      setEmailCode("");
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-split">
      {demoOpen && (
        <DemoModal
          onClose={() => setDemoOpen(false)}
          onStart={() => {
            setDemoOpen(false);
            setMode("login");
            setWay("password");
          }}
        />
      )}

      {/* 顶部画报：定位 + 四个能力 + 数据边界 */}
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

          <div className="login-poster">
            <div className="login-poster-head">
              <span>平台能做的四件事</span>
              <button className="login-demo-btn" onClick={() => setDemoOpen(true)}>
                看 3 分钟演示 →
              </button>
            </div>
            <div className="cap-grid">
              {CAPABILITIES.map((c) => (
                <div className="cap-card" key={c.title}>
                  <span className="cap-tag">{c.tag}</span>
                  <strong>{c.title}</strong>
                  <p>{c.desc}</p>
                </div>
              ))}
            </div>
          </div>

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
            <SplitText
              as="h1"
              text={
                mode === "reset"
                  ? "找回密码"
                  : mode === "register"
                    ? "注册账号"
                    : way === "phone"
                      ? "手机号登录"
                      : way === "email"
                        ? "邮箱登录"
                        : "登录"
              }
              step={70}
            />
            <Reveal variant="blur" delay={160} as="p">
              {mode === "reset"
                ? "向已验证的邮箱发验证码，重置后旧会话全部退出"
                : mode === "register"
                  ? "用户名和邮箱一起注册，邮箱验证通过后账号才生效"
                  : way === "phone"
                    ? "手机号未注册会自动开通账号，数据只属于你自己"
                    : way === "email"
                      ? "邮箱未注册会自动开通账号；验证码同时完成邮箱验证"
                      : "登录后进入你的政策工作台"}
            </Reveal>
          </div>

          <div className="login-tabs">
            <button className={`login-tab${mode === "login" ? " on" : ""}`} onClick={() => setMode("login")}>
              登录
            </button>
            <button className={`login-tab${mode === "register" ? " on" : ""}`} onClick={() => setMode("register")}>
              注册
            </button>
            <button className={`login-tab${mode === "reset" ? " on" : ""}`} onClick={() => setMode("reset")}>
              找回密码
            </button>
          </div>

          <div className="login-form">
            {linkBad && !error ? (
              <div className="callout warn" style={{ marginBottom: 8 }}>
                当前网络到服务器的连接不稳定，登录可能失败。
                <button
                  onClick={checkLink}
                  disabled={checking}
                  style={{
                    marginLeft: 8,
                    background: "none",
                    border: "none",
                    padding: 0,
                    font: "inherit",
                    color: "inherit",
                    textDecoration: "underline",
                    cursor: "pointer",
                  }}
                >
                  {checking ? "检测中…" : "重新检测"}
                </button>
              </div>
            ) : null}

            {mode === "login" ? (
              <>
                <div className="login-ways">
                  <button className={`login-way${way === "password" ? " on" : ""}`} onClick={() => { setWay("password"); setError(""); setNotice(""); }}>
                    账号密码
                  </button>
                  <button className={`login-way${way === "phone" ? " on" : ""}`} onClick={() => { setWay("phone"); setError(""); setNotice(""); }}>
                    手机验证码
                  </button>
                  <button className={`login-way${way === "email" ? " on" : ""}`} onClick={() => { setWay("email"); setError(""); setNotice(""); }}>
                    邮箱验证码
                  </button>
                </div>

                {way === "password" ? (
                  <>
                    <label className="field">
                      <span>用户名或邮箱</span>
                      <input
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        placeholder="用户名或已验证邮箱"
                        autoComplete="username"
                        onKeyDown={(e) => e.key === "Enter" && submitLogin()}
                      />
                    </label>

                    <label className="field">
                      <span>密码</span>
                      <input
                        type="password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="请输入密码"
                        autoComplete="current-password"
                        onKeyDown={(e) => e.key === "Enter" && submitLogin()}
                      />
                    </label>

                    {devEmailCode ? (
                      <div className="callout warn" style={{ marginTop: 4 }}>
                        本地调试模式：本次邮箱验证码为 <strong>{devEmailCode}</strong>（正式环境将通过邮件发送）
                      </div>
                    ) : null}

                    {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

                    <button className="btn" onClick={submitLogin} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
                      {loading ? retryTip || "登录中…" : "登录"}
                    </button>

                    <div className="login-note">
                      密码使用 scrypt 加盐哈希存储，服务端不保存明文；会话令牌可随时撤销。
                      忘记密码可通过已验证邮箱重置，重置后旧会话全部退出。
                    </div>
                  </>
                ) : way === "phone" ? (
                  <>
                    <label className="field">
                      <span>手机号</span>
                      <input
                        value={phone}
                        onChange={(e) => setPhone(e.target.value.replace(/[^\d+\s-]/g, ""))}
                        placeholder="11 位手机号"
                        inputMode="tel"
                        autoComplete="tel"
                      />
                    </label>

                    <label className="field">
                      <span>验证码</span>
                      <div className="code-row">
                        <input
                          value={code}
                          onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                          placeholder="6 位数字"
                          inputMode="numeric"
                          onKeyDown={(e) => e.key === "Enter" && submitPhone()}
                        />
                        <CodeSendButton sending={sending} countdown={countdown} onClick={sendCode} />
                      </div>
                    </label>

                    {devCode ? (
                      <div className="callout warn" style={{ marginTop: 4 }}>
                        本地演示模式：本次验证码为 <strong>{devCode}</strong>（正式环境将通过短信下发）
                      </div>
                    ) : null}

                    {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

                    <button className="btn" onClick={submitPhone} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
                      {loading ? retryTip || "验证中…" : "登录"}
                    </button>

                    <div className="login-note">
                      验证码 5 分钟内有效、一次一用；同一号码 60 秒内只能获取一次。
                      忘记密码时也可用已验证邮箱找回。
                    </div>
                  </>
                ) : (
                  <>
                    <label className="field">
                      <span>邮箱</span>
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
                          value={emailCode}
                          onChange={(e) => setEmailCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                          placeholder="6 位数字"
                          inputMode="numeric"
                          onKeyDown={(e) => e.key === "Enter" && submitEmail()}
                        />
                        <CodeSendButton
                          sending={emailSending}
                          countdown={emailCountdown}
                          onClick={() => sendEmailCode("login")}
                        />
                      </div>
                    </label>

                    {devEmailCode ? (
                      <div className="callout warn" style={{ marginTop: 4 }}>
                        本地调试模式：本次邮箱验证码为 <strong>{devEmailCode}</strong>（正式环境将通过邮件发送）
                      </div>
                    ) : null}

                    {notice ? <div className="callout good" style={{ marginTop: 4 }}>{notice}</div> : null}
                    {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

                    <button className="btn" onClick={submitEmail} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
                      {loading ? retryTip || "登录中…" : "登录"}
                    </button>

                    <div className="login-note">
                      邮箱未注册会自动开通账号，验证码同时完成邮箱验证。
                      验证码 5 分钟内有效、一次一用；同一邮箱 60 秒内只能获取一次。
                    </div>
                  </>
                )}
              </>
            ) : mode === "register" ? (
              <>
                <label className="field">
                  <span>用户名</span>
                  <input
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="字母开头，3–32 位"
                    autoComplete="username"
                  />
                </label>

                <label className="field">
                  <span>显示名称（可选）</span>
                  <input
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder="怎么称呼你"
                  />
                </label>

                <label className="field">
                  <span>邮箱</span>
                  <input
                    value={email}
                    onChange={(e) => setEmail(e.target.value.trim())}
                    placeholder="name@example.com"
                    inputMode="email"
                    autoComplete="email"
                  />
                </label>

                <label className="field">
                  <span>图形验证码</span>
                  <div className="code-row">
                    <input
                      value={captchaCode}
                      onChange={(e) => setCaptchaCode(e.target.value.replace(/[^A-Za-z0-9]/g, "").slice(0, 4).toUpperCase())}
                      placeholder="4 位字符"
                      inputMode="text"
                    />
                    {captchaImage ? (
                      <img
                        src={captchaImage}
                        alt="图形验证码"
                        onClick={() => void loadCaptcha()}
                        style={{ cursor: "pointer", width: 132, height: 48, borderRadius: 8, border: "1px solid hsl(var(--color-line))" }}
                      />
                    ) : (
                      <button className="btn" onClick={() => void loadCaptcha()} disabled={emailSending}>
                        获取验证码
                      </button>
                    )}
                  </div>
                </label>

                <label className="field">
                  <span>邮箱验证码</span>
                  <div className="code-row">
                    <input
                      value={emailCode}
                      onChange={(e) => setEmailCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      placeholder="6 位数字"
                      inputMode="numeric"
                    />
                    <CodeSendButton
                      sending={emailSending}
                      countdown={emailCountdown}
                      onClick={() => sendEmailCode("register")}
                    />
                  </div>
                </label>

                <label className="field">
                  <span>密码</span>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="至少 8 位，含字母和数字"
                    autoComplete="new-password"
                    onKeyDown={(e) => e.key === "Enter" && submitRegister()}
                  />
                </label>

                {devEmailCode ? (
                  <div className="callout warn" style={{ marginTop: 4 }}>
                    本地调试模式：本次邮箱验证码为 <strong>{devEmailCode}</strong>（正式环境将通过邮件发送）
                  </div>
                ) : null}

                {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

                <button className="btn" onClick={submitRegister} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
                  {loading ? retryTip || "注册中…" : "创建账号"}
                </button>

                <div className="login-note">
                  注册需要用户名和邮箱一起；邮箱验证码用于确认邮箱归属，验证通过后账号才生效。
                  验证码 5 分钟内有效、一次一用；同一邮箱 60 秒内只能获取一次；同一 IP 每日注册次数有限。
                  注册邮箱不支持使用 + 子地址，请使用主邮箱地址。
                </div>
              </>
            ) : (
              <>
                <label className="field">
                  <span>注册邮箱</span>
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
                      value={emailCode}
                      onChange={(e) => setEmailCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      placeholder="6 位数字"
                      inputMode="numeric"
                    />
                    <CodeSendButton
                      sending={emailSending}
                      countdown={emailCountdown}
                      onClick={() => sendEmailCode("reset")}
                    />
                  </div>
                </label>

                <label className="field">
                  <span>新密码</span>
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="至少 8 位，含字母和数字"
                    autoComplete="new-password"
                    onKeyDown={(e) => e.key === "Enter" && submitReset()}
                  />
                </label>

                {devEmailCode ? (
                  <div className="callout warn" style={{ marginTop: 4 }}>
                    本地调试模式：本次邮箱验证码为 <strong>{devEmailCode}</strong>（正式环境将通过邮件发送）
                  </div>
                ) : null}

                {notice ? <div className="callout good" style={{ marginTop: 4 }}>{notice}</div> : null}
                {error ? <div className="callout bad" style={{ marginTop: 4 }}>{error}</div> : null}

                <button className="btn" onClick={submitReset} disabled={loading} style={{ width: "100%", marginTop: 8 }}>
                  {loading ? "重置中…" : "重置密码"}
                </button>

                <div className="login-note">
                  重置成功后旧会话会全部退出；请用新密码重新登录。
                </div>
              </>
            )}

            <div className="login-demo-inline">
              第一次来？<button onClick={() => setDemoOpen(true)}>先看演示案例</button>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
