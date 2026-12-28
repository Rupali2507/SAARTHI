// Small settings store kept in the browser (no login in the prototype).
// useSyncExternalStore keeps server and browser renders consistent.

import { useSyncExternalStore } from "react";

export type Settings = {
  role: "worker" | "reviewer";
  language: "auto" | "en" | "hi";
  largeText: boolean;
  readAloud: boolean;
  readAloudExplicit: boolean;
  highContrast: boolean;
  workerId: number | null;
};

const KEY = "saarthi.settings";
const DEFAULTS: Settings = { role: "worker", language: "auto", largeText: false, readAloud: true, readAloudExplicit: false, highContrast: false, workerId: null };

let cachedText: string | null = null;
let cachedValue: Settings = DEFAULTS;
const listeners = new Set<() => void>();

function readStorage(): string | null {
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

function getSnapshot(): Settings {
  const text = readStorage();
  if (text !== cachedText) {
    cachedText = text;
    try {
      if (!text) {
        cachedValue = DEFAULTS;
      } else {
        const saved = JSON.parse(text) as Partial<Settings>;
        cachedValue = {
          ...DEFAULTS,
          ...saved,
          // Prior versions stored false as the default. Treat that as automatic audio,
          // while preserving any explicit choice made with the new voice toggle.
          readAloud: saved.readAloudExplicit ? Boolean(saved.readAloud) : true,
        };
      }
    } catch {
      cachedValue = DEFAULTS;
    }
  }
  return cachedValue;
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

export function updateSettings(change: Partial<Settings>) {
  const next = {
    ...getSnapshot(),
    ...change,
    ...(Object.hasOwn(change, "readAloud") ? { readAloudExplicit: true } : {}),
  };
  try {
    window.localStorage.setItem(KEY, JSON.stringify(next));
  } catch {
    // Storage blocked: keep it in memory for this visit.
    cachedText = null;
    cachedValue = next;
  }
  listeners.forEach((listener) => listener());
}

export function useSettings(): Settings {
  return useSyncExternalStore(subscribe, getSnapshot, () => DEFAULTS);
}
