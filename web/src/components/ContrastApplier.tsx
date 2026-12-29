"use client";

import { useEffect } from "react";
import { useSettings } from "@/lib/settings";

export function ContrastApplier() {
  const { highContrast, largeText, language, theme } = useSettings();
  useEffect(() => {
    const colorPreference = window.matchMedia("(prefers-color-scheme: light)");
    const applyTheme = () => {
      const resolvedTheme = theme === "system" ? (colorPreference.matches ? "light" : "dark") : theme;
      document.documentElement.dataset.theme = resolvedTheme;
      const themeColor = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
      if (themeColor) themeColor.content = resolvedTheme === "light" ? "#f7f6f2" : "#191919";
    };

    applyTheme();
    if (theme === "system") colorPreference.addEventListener("change", applyTheme);
    document.documentElement.dataset.contrast = highContrast ? "high" : "normal";
    document.documentElement.dataset.text = largeText ? "large" : "normal";
    document.documentElement.lang = language === "hi" ? "hi" : "en";
    return () => colorPreference.removeEventListener("change", applyTheme);
  }, [highContrast, largeText, language, theme]);
  return null;
}
