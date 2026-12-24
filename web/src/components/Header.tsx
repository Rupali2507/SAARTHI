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
          SAARTHI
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
            onChange={() => updateSettings({ language: "en" })}
          >
            <option value="en">English</option>
            <option value="hi" disabled>
              हिन्दी (soon)
            </option>
            <option value="hinglish" disabled>
              Hinglish (soon)
            </option>
          </select>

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