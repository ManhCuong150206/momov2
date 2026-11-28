import React from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/plus-jakarta-sans";
import App from "./App.jsx";
import { applyTheme } from "./shared/ThemeToggle.jsx";
import "./shared/styles.css";

applyTheme();
createRoot(document.getElementById("root")).render(<App />);
