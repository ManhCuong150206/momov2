import React, { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

const storageKey = "scamshield.theme";
const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");

function readPreference() {
  try {
    const saved = localStorage.getItem(storageKey);
    return saved === "light" || saved === "dark" ? saved : null;
  } catch {
    return null;
  }
}

let preference = readPreference();

export function applyTheme() {
  const theme = preference ?? (systemTheme.matches ? "dark" : "light");
  document.documentElement.dataset.theme = theme;
  return theme;
}

export function ThemeToggle() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme);
  const dark = theme === "dark";

  useEffect(() => {
    function sync() {
      setTheme(applyTheme());
    }

    function syncStorage(event) {
      if (event.key === storageKey || event.key === null) {
        preference = readPreference();
        sync();
      }
    }

    sync();
    systemTheme.addEventListener("change", sync);
    window.addEventListener("storage", syncStorage);
    return () => {
      systemTheme.removeEventListener("change", sync);
      window.removeEventListener("storage", syncStorage);
    };
  }, []);

  function toggle() {
    preference = dark ? "light" : "dark";
    try {
      localStorage.setItem(storageKey, preference);
    } catch {
      // The selection can still be used in the current page.
    }
    setTheme(applyTheme());
  }

  return (
    <button type="button" className="icon-button theme-toggle" onClick={toggle} aria-pressed={dark}
      aria-label="Chế độ tối" title={dark ? "Chuyển sang chế độ sáng" : "Chuyển sang chế độ tối"}>
      {dark ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
    </button>
  );
}
