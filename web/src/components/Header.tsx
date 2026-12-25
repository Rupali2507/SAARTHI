"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { updateSettings, useSettings } from "@/lib/settings";

export function Header() {
  const settings = useSettings();
  const router = useRouter();

  function chooseRole(role: "worker" | "reviewer") {
    updateSettings({ role });
    router.push(role === "worker" ? "/" : "/reviewer");
  }

  return (
    <header className="sticky top-0 z-10 border-b border-border bg-surface">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2 px-4 py-2">
        <Link href="/" className="tap flex items-center text-lg font-bold text-brand">
          <span aria-hidden className="mr-2 grid size-8 place-items-center rounded-[10px] bg-brand text-brand-contrast">
            ≋
          </span>
          <span className="leading-tight text-foreground">
            SAARTHI
            <span className="block text-xs font-medium text-muted">
              {settings.role === "worker" ? "Field Worker" : "Reviewer"}
            </span>
          </span>
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Role" className="flex overflow-hidden rounded-lg border border-border">
            {(["worker", "reviewer"] as const).map((role) => (
              <button
                key={role}
                type="button"
                aria-pressed={settings.role === role}
                onClick={() => chooseRole(role)}
                className={`tap px-3 text-sm font-semibold capitalize ${
                  settings.role === role ? "bg-brand text-brand-contrast" : "bg-surface text-foreground"
                }`}
              >
                {role}
              </button>
            ))}
          </div>

          <label className="sr-only" htmlFor="language">
            Language
          </label>
          <select
            id="language"
            className="field !w-auto !min-h-[44px]"
            value={settings.language}
            onChange={(event) => updateSettings({ language: event.target.value as "auto" | "en" | "hi" })}
          >
            <option value="auto">Auto</option>
            <option value="en">English</option>
            <option value="hi">हिन्दी</option>
          </select>

          <button
            type="button"
            className="btn"
            aria-pressed={settings.largeText}
            onClick={() => updateSettings({ largeText: !settings.largeText })}
          >
            A+
          </button>

          <button
            type="button"
            className="btn"
            aria-pressed={settings.highContrast}
            onClick={() => updateSettings({ highContrast: !settings.highContrast })}
          >
            Contrast
          </button>
        </div>
      </div>
    </header>
  );
}