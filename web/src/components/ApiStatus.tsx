"use client";

import { useLoad } from "@/lib/use-load";

/** Footer line that confirms which build the demo is talking to. */
export function ApiStatus() {
  const health = useLoad<{ status: string }>("/health");
  const version = useLoad<{ version: string }>("/version");

  let text = "Checking server…";
  if (health.error) text = "Server not reachable";
  else if (health.data) text = `Server ${health.data.status}, version ${version.data?.version ?? "?"}`;

  return (
    <footer className="mx-auto max-w-5xl px-4 py-6 text-center text-xs text-muted" aria-live="polite">
      {text}
    </footer>
  );
}