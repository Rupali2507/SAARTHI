"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { BrandMark } from "@/components/BrandMark";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";
import { api, type AuthUser } from "@/lib/api";
import { updateSettings, useSettings } from "@/lib/settings";
import { useLoad } from "@/lib/use-load";

function HeaderContent() {
  const settings = useSettings();
  const router = useRouter();
  const pathname = usePathname();

  const isPublicPage =
    pathname === "/" || pathname === "/home" || pathname === "/login";

  const account = useLoad<AuthUser>(isPublicPage ? null : "/auth/me");

  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    if (isPublicPage) return;

    const onAuthRequired = () => router.replace("/login");

    window.addEventListener("saarthi:auth-required", onAuthRequired);

    return () => {
      window.removeEventListener("saarthi:auth-required", onAuthRequired);
    };
  }, [isPublicPage, router]);

  if (isPublicPage) return null;

  async function signOut() {
    setSigningOut(true);

    try {
      await api.post("/auth/logout");
    } catch {
      // Local sign-out still navigates away if the API is unavailable.
    }

    router.replace("/login");
  }

  if (!account.data) return null;

  const home = account.data.role === "worker" ? "/workspace" : "/reviewer";

  if (pathname === "/workspace") {
    return (
      <nav aria-label="Workspace navigation" className="workspace-nav">
        <div className="workspace-nav-inner">
          <Link href="/workspace" className="workspace-nav-brand">
            <BrandMark width={44} height={34} />
            <span>SAARTHI</span>
          </Link>

          <div className="workspace-nav-actions">
            <ThemeSwitcher />

            <button
              type="button"
              className="btn"
              onClick={signOut}
              disabled={signingOut}
            >
              {signingOut ? "Logging out…" : "Log out"}
            </button>
          </div>
        </div>
      </nav>
    );
  }

  return (
    <header className="site-header sticky top-0 z-10 border-b border-border">
      <div className="site-header-inner flex flex-wrap items-center justify-between gap-2">
        <Link
          href={home}
          className="site-brand tap flex items-center text-lg font-bold"
        >
          <BrandMark className="site-brand-mark mr-2" />

          <span className="leading-tight text-foreground">
            <span className="site-wordmark">SAARTHI</span>

            <span className="block text-xs font-medium text-muted">
              {account.data.role === "worker" ? "Field Worker" : "Reviewer"}
            </span>
          </span>
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          {!pathname.startsWith("/reviewer") && <>
          <label className="sr-only" htmlFor="language">
            Language
          </label>

          <select
            id="language"
            className="site-control field !w-auto !min-h-[44px]"
            value={settings.language}
            onChange={(event) =>
              updateSettings({
                language: event.target.value as "auto" | "en" | "hi",
              })
            }
          >
            <option value="auto">Auto</option>
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
          </select>
          </>}

          <ThemeSwitcher />

          {!pathname.startsWith("/reviewer") && <>
          <button
            type="button"
            className="site-control btn"
            aria-pressed={settings.largeText}
            onClick={() => updateSettings({ largeText: !settings.largeText })}
          >
            A+
          </button>

          <button
            type="button"
            className="site-control btn"
            aria-pressed={settings.highContrast}
            onClick={() =>
              updateSettings({ highContrast: !settings.highContrast })
            }
          >
            Contrast
          </button>
          </>}

          <button
            type="button"
            className="site-control btn"
            onClick={signOut}
            disabled={signingOut}
          >
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </div>
    </header>
  );
}

export function Header() {
  return (
    <Suspense fallback={null}>
      <HeaderContent />
    </Suspense>
  );
}
