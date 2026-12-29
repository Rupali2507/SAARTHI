"use client";

import { updateSettings, useSettings } from "@/lib/settings";
import { useSyncExternalStore } from "react";

function subscribeToColorScheme(listener: () => void) {
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}

export function ThemeSwitcher() {
  const { theme } = useSettings();
  const systemDark = useSyncExternalStore(subscribeToColorScheme, () => window.matchMedia("(prefers-color-scheme: dark)").matches, () => true);
  const dark = theme === "dark" || (theme === "system" && systemDark);

  return (
      <button type="button" className="theme-icon-toggle"
        aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
        title={dark ? "Switch to light theme" : "Switch to dark theme"}
        onClick={() => updateSettings({ theme: dark ? "light" : "dark" })}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          {dark ? (
            <><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>
          ) : (
            <path d="M20.9 13.3A9 9 0 0 1 10.7 3.1a9 9 0 1 0 10.2 10.2Z" />
          )}
        </svg>
      </button>
  );
}
