"use client";

import { useEffect } from "react";
import { useSettings } from "@/lib/settings";

export function ContrastApplier() {
  const { highContrast, largeText } = useSettings();
  useEffect(() => {
    document.documentElement.dataset.contrast = highContrast ? "high" : "normal";
    document.documentElement.dataset.text = largeText ? "large" : "normal";
  }, [highContrast, largeText]);
  return null;
}