import React, { useEffect } from "react";
import { Bell, ChevronDown, FlaskConical, LogOut, ShieldCheck } from "lucide-react";
import { ThemeToggle } from "./ThemeToggle.jsx";
import { usePageMotion } from "./usePageMotion.js";

export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark"><ShieldCheck size={22} /></span>
      <span>Scam<span className="brand-accent">Shield</span></span>
    </div>
  );
}

export function Layout({ me, nav, active, onNavigate, onLogout, title, staff, notificationCount, children }) {
  const workspace = usePageMotion(`${active}:${title}`);
  useEffect(() => { window.scrollTo(0, 0); }, [title]);

  return (
    <div className={`app ${staff ? "staff" : "personal"}`}>
      <a className="skip-link" href="#main-content">Đến nội dung chính</a>
      <aside className="sidebar">
        <Brand />
        <nav aria-label="Điều hướng chính">
          <span className="nav-caption">{staff ? "VẬN HÀNH" : "KHÔNG GIAN CỦA BẠN"}</span>
          {nav.map(({ id, label, icon: Icon }) => (
            <button key={id} className={active === id ? "on" : ""} aria-current={active === id ? "page" : undefined} onClick={() => onNavigate(id)}>
              <Icon size={19} aria-hidden="true" /> <span>{label}</span>
              {id === "notes" && notificationCount > 0 && <span className="count">{notificationCount}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot"><FlaskConical size={17} aria-hidden="true" /><span><strong>Bản dùng thử</strong><small>Dữ liệu mô phỏng</small></span></div>
      </aside>
      <div className="app-body">
        <header className="topbar">
          <div className="breadcrumbs"><span>{staff ? "Cổng nhân viên" : "Ví mô phỏng"}</span><span>/</span><strong>{title}</strong></div>
          <div className="topbar-brand"><Brand /></div>
          <div className="account-tools">
            <ThemeToggle />
            {!staff && <button type="button" className="icon-button" onClick={() => onNavigate("notes")} aria-label="Mở thông báo"><Bell size={19} />{notificationCount > 0 && <i />}</button>}
            <details className="profile-menu">
              <summary aria-label="Menu tài khoản">
                <span className="avatar">{me.name.trim().split(/\s+/).slice(-2).map((word) => word[0]).join("").toUpperCase()}</span>
                <span className="profile-text"><strong>{me.name}</strong><small>{staff ? "Nhân viên" : "Người dùng"}</small></span>
                <ChevronDown size={14} />
              </summary>
              <button type="button" className="secondary logout" onClick={onLogout}><LogOut size={16} /> Đăng xuất</button>
            </details>
          </div>
        </header>
        <main id="main-content" className="workspace" tabIndex={-1} ref={workspace}>{children}</main>
      </div>
    </div>
  );
}

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="empty">
      <span className="tile"><Icon size={23} aria-hidden="true" /></span>
      <strong>{title}</strong>
      {children && <p className="muted">{children}</p>}
    </div>
  );
}
