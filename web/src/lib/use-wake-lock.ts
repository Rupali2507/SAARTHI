import { useEffect } from "react";

/** Keep the phone screen awake while this screen is open (where the browser allows it). */
export function useWakeLock() {
  useEffect(() => {
    let lock: WakeLockSentinel | null = null;
    let stopped = false;

    async function request() {
      try {
        if ("wakeLock" in navigator && document.visibilityState === "visible") {
          lock = await navigator.wakeLock.request("screen");
          if (stopped) await lock.release();
        }
      } catch {
        // Not supported, or the battery is low. The task still works.
      }
    }

    request();
    // The browser drops the lock when the tab is hidden, so ask again on return.
    document.addEventListener("visibilitychange", request);

    return () => {
      stopped = true;
      document.removeEventListener("visibilitychange", request);
      lock?.release().catch(() => {});
    };
  }, []);
}