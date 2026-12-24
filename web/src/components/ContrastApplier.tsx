"use client";

import { useEffect } from "react";
import { useSettings } from "@/lib/settings";

/** Puts the high-contrast choice on the <html> tag so the CSS tokens switch. */
export function ContrastApplier() {
  const { highContrast } = useSettings();

  useEffect(() => {
    document.documentElement.dataset.contrast = highContrast ? "high" : "normal";
  }, [highContrast]);

  return null;
}