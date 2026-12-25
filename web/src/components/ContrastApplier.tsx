"use client";

import { useEffect } from "react";
import { useSettings } from "@/lib/settings";

export function ContrastApplier() {
  const { highContrast, largeText, language } = useSettings();
  useEffect(() => {
    document.documentElement.dataset.contrast = highContrast ? "high" : "normal";
    document.documentElement.dataset.text = largeText ? "large" : "normal";
    document.documentElement.lang = language === "hi" ? "hi" : "en";
  }, [highContrast, largeText, language]);
  return null;
}