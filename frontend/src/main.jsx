import React, { lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/plus-jakarta-sans";
import App from "./App.jsx";
import { applyTheme } from "./shared/ThemeToggle.jsx";
import "./shared/styles.css";

applyTheme();
const GlassyDashboardDemo = lazy(() => import("./components/GlassyDashboardDemo.tsx"));
const preview = window.location.pathname.replace(/\/$/, "") === "/glassy-dashboard";
createRoot(document.getElementById("root")).render(
  preview ? <Suspense fallback={<p role="status">Đang tải giao diện mẫu…</p>}>
    <GlassyDashboardDemo />
  </Suspense> : <App />
);
