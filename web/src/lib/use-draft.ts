import { useState } from "react";

/**
 * A text value that is also kept in the phone's local storage, so a typed entry
 * survives a refresh or a locked screen. Only use it in components that render after
 * the page has loaded in the browser.
 */
export function useDraft(key: string, saved: string): [string, (value: string) => void, () => void] {
  const [value, setValue] = useState(() => {
    try {
      return window.localStorage.getItem(key) ?? saved;
    } catch {
      return saved;
    }
  });

  function change(next: string) {
    setValue(next);
    try {
      window.localStorage.setItem(key, next);
    } catch {
      // Storage blocked: the value just stays in memory.
    }
  }

  function clear() {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // nothing to do
    }
  }

  return [value, change, clear];
}