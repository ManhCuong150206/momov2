import React, { lazy, Suspense, useState } from "react";
import { session } from "./shared/api.js";
import { resetLive } from "./shared/live.js";
import Login from "./modules/auth/Login.jsx";
const UserApp = lazy(() => import("./modules/wallet/UserApp.jsx"));
const StaffApp = lazy(() => import("./modules/cases/StaffApp.jsx"));

/** Chọn màn hình theo vai trò. Mỗi module frontend tương ứng một module backend cùng tên. */
export default function App() {
  const [s, setS] = useState(session.get());
  const logout = () => {
    resetLive();
    session.clear();
    setS(null);
  };
  if (!s) return <Login onDone={setS} />;
  return <Suspense fallback={<p className="page-loading" role="status">Đang mở không gian làm việc…</p>}>
    {s.role === "staff" ? <StaffApp me={s} onLogout={logout} /> : <UserApp me={s} onLogout={logout} />}
  </Suspense>;
}
