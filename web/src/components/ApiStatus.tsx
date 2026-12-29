"use client";

import { Suspense } from "react";
import { usePathname } from "next/navigation";
import { useLoad } from "@/lib/use-load";

function ApiStatusContent() {
  const pathname = usePathname();

  const isPublicPage =
    pathname === "/" || pathname === "/home" || pathname === "/login";

  const health = useLoad<{ status: string }>(isPublicPage ? null : "/health");

  const version = useLoad<{ version: string }>(
    isPublicPage ? null : "/version",
  );

  if (isPublicPage) {
    return null;
  }

  let text = "Checking server…";

  if (health.error) {
    text = "Server not reachable";
  } else if (health.data) {
    text = `Server ${health.data.status}, version ${
      version.data?.version ?? "?"
    }`;
  }

  return (
    <footer
      className="mx-auto max-w-5xl px-4 py-6 text-center text-xs text-muted"
      aria-live="polite"
    >
      {text}
    </footer>
  );
}

export function ApiStatus() {
  return (
    <Suspense fallback={null}>
      <ApiStatusContent />
    </Suspense>
  );
}
