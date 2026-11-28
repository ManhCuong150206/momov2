import React, { useState } from "react";
import { ArrowRight, Eye, EyeOff, FlaskConical, ShieldCheck } from "lucide-react";
import { api, session } from "../../shared/api.js";
import { Brand } from "../../shared/Layout.jsx";
import { ThemeToggle } from "../../shared/ThemeToggle.jsx";
import { usePageMotion } from "../../shared/usePageMotion.js";

const demos = [
  ["user_demo", "Người dùng"],
  ["staff_demo_1", "Nhân viên 1"],
  ["staff_demo_2", "Nhân viên 2"],
];

function ForgotPassword({ initialUsername, onBack }) {
  const [step, setStep] = useState("request");
  const [username, setU] = useState(initialUsername || "");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(fn) {
    setBusy(true);
    setErr("");
    try { await fn(); } catch (error) { setErr(error.message); } finally { setBusy(false); }
  }

  const request = (e) => { e.preventDefault(); run(async () => {
    const r = await api.post("/auth/forgot-password", { username, phone });
    setMsg(r.message);
    if (!r.demo) setStep("verify");
  }); };

  const reset = (e) => { e.preventDefault();
    if (pw !== pw2) { setErr("Hai lần nhập mật khẩu mới không khớp."); return; }
    run(async () => {
      const r = await api.post("/auth/reset-password", { username, code, new_password: pw });
      onBack(r.message);
    });
  };

  return (
    <div className="login-content">
      <h2>Quên mật khẩu</h2>
      {step === "request" ? (
        <form onSubmit={request}>
          <p className="muted">Nhập tên đăng nhập và số điện thoại đã đăng ký. Mã xác nhận 6 số sẽ được gửi qua SMS.</p>
          <label htmlFor="fp-user">Tên đăng nhập</label>
          <input id="fp-user" value={username} onChange={(e) => setU(e.target.value)} autoCapitalize="off" autoComplete="username" required />
          <label htmlFor="fp-phone">Số điện thoại đăng ký</label>
          <input id="fp-phone" value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" autoComplete="tel" required minLength={8} maxLength={15} />
          {msg && <div className="ok" role="status">{msg}</div>}
          {err && <div className="error" role="alert">{err}</div>}
          <button className="login-submit" disabled={busy}>{busy ? "Đang gửi…" : "Gửi mã xác nhận"} <ArrowRight size={18} /></button>
        </form>
      ) : (
        <form onSubmit={reset}>
          {msg && <div className="ok" role="status">{msg}</div>}
          <label htmlFor="fp-code">Mã xác nhận (6 số)</label>
          <input id="fp-code" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" required pattern="\d{6}" />
          <label htmlFor="fp-pw">Mật khẩu mới</label>
          <input id="fp-pw" type="password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" required minLength={8} />
          <label htmlFor="fp-pw2">Nhập lại mật khẩu mới</label>
          <input id="fp-pw2" type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" required minLength={8} />
          <p className="small muted">Ít nhất 8 ký tự, có cả chữ và số. Không chia sẻ mã xác nhận cho bất kỳ ai, kể cả nhân viên.</p>
          {err && <div className="error" role="alert">{err}</div>}
          <button className="login-submit" disabled={busy}>{busy ? "Đang lưu…" : "Đặt lại mật khẩu"} <ArrowRight size={18} /></button>
        </form>
      )}
      <p className="small muted">Môi trường mô phỏng: SMS không được gửi thật. Tài khoản dùng thử không đặt lại mật khẩu được.</p>
      <button type="button" className="link" onClick={() => onBack("")}>← Quay lại đăng nhập</button>
    </div>
  );
}

export default function Login({ onDone }) {
  const [username, setU] = useState("user_demo");
  const [password, setP] = useState("Demo@1234");
  const [err, setErr] = useState("");
  const [locked, setLocked] = useState(false);
  const [notice, setNotice] = useState("");
  const [forgot, setForgot] = useState(false);
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const page = usePageMotion(forgot, forgot ? ".login-content" : ".login-visual, .login-content");

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    setNotice("");
    try {
      const next = await api.post("/auth/login", { username, password });
      session.set(next);
      onDone(next);
    } catch (error) {
      setErr(error.message);
      setLocked(error.status === 429);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login" ref={page}>
      <section className="login-visual shield-art">
        <Brand />
        <div className="login-intro">
          <span className="hero-label"><ShieldCheck size={16} /> TRỢ LÝ CHỐNG LỪA ĐẢO</span>
          <h1>Bình tĩnh trước<br />giao dịch lạ.</h1>
          <p>Kiểm tra tin nhắn “chuyển nhầm tiền” và nhờ nhân viên xác minh ngay trong ví mô phỏng.</p>
        </div>
        <div className="login-demo-label"><FlaskConical size={16} /> Bản dùng thử · Dữ liệu mô phỏng</div>
      </section>
      <section className="login-panel">
        <div className="login-theme"><ThemeToggle /></div>
        {forgot ? (
          <ForgotPassword initialUsername={username} onBack={(m) => { setForgot(false); setNotice(m); setErr(""); setLocked(false); }} />
        ) : (
        <div className="login-content">
          <h2>Đăng nhập</h2>
          <p className="muted">Lần đầu dùng thử? Chọn Người dùng rồi bấm Đăng nhập để mở ví mẫu. Chọn Nhân viên khi muốn thử xử lý hồ sơ.</p>
          <div className="demo-accounts" aria-label="Tài khoản dùng thử">
            {demos.map(([value, label]) => (
              <button key={value} type="button" className="chip" aria-pressed={username === value} disabled={busy} onClick={() => { setU(value); setP("Demo@1234"); setErr(""); setLocked(false); }}>
                {label}
              </button>
            ))}
          </div>
          <form onSubmit={submit}>
            <label htmlFor="username">Tên đăng nhập</label>
            <input id="username" value={username} onChange={(e) => setU(e.target.value)} autoCapitalize="off" autoComplete="username" readOnly={busy} required />
            <label htmlFor="password">Mật khẩu</label>
            <div className="password-field">
              <input id="password" type={showPassword ? "text" : "password"} value={password} onChange={(e) => setP(e.target.value)} autoComplete="current-password" readOnly={busy} required />
              <button type="button" className="icon-button" aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"} aria-controls="password" onClick={() => setShowPassword((visible) => !visible)}>
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
            {notice && <div className="ok" role="status">{notice}</div>}
            {err && <div className={locked ? "error lock-warning" : "error"} role="alert">{err}</div>}
            <button className="login-submit" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"} <ArrowRight size={18} /></button>
            <button type="button" className={locked ? "link forgot-link strong" : "link forgot-link"} onClick={() => setForgot(true)}>Quên mật khẩu?</button>
          </form>
        </div>
        )}
      </section>
    </main>
  );
}
