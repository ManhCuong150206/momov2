import React, { useState } from "react";
import { session } from "./shared/api.js";
import { resetLive } from "./shared/live.js";
import Login from "./modules/auth/Login.jsx";
import UserApp from "./modules/wallet/UserApp.jsx";
import StaffApp from "./modules/cases/StaffApp.jsx";

/** Chọn màn hình theo vai trò. Mỗi module frontend tương ứng một module backend cùng tên. */
export default function App() {
  const [s, setS] = useState(session.get());
  const logout = () => {
    resetLive();
    session.clear();
    setS(null);
  };
  if (!s) return <Login onDone={setS} />;
  return s.role === "staff" ? <StaffApp me={s} onLogout={logout} /> : <UserApp me={s} onLogout={logout} />;
}