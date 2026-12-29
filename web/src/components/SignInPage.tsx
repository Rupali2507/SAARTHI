"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";
import { api, type AuthUser } from "@/lib/api";

type Mode = "signin" | "create";

export function SignInPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("signin");
  const [role, setRole] = useState<"worker" | "reviewer">("worker");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function openWorkspace(account: AuthUser) {
    router.push(account.role === "reviewer" ? "/reviewer" : "/workspace");
  }

  async function signIn(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      openWorkspace(await api.post<AuthUser>("/auth/login", { phone: phone.trim(), password }));
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  async function createAccount(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      openWorkspace(await api.post<AuthUser>("/auth/register", {
        name: name.trim(),
        phone: phone.trim(),
        password,
      }));
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  async function useDemo() {
    setBusy(true);
    setError("");
    try {
      openWorkspace(await api.post<AuthUser>("/auth/demo"));
    } catch (problem) {
      setError((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="signin-page">
      <header className="signin-header">
        <Link href="/home" className="signin-brand" aria-label="SAARTHI home">
          <BrandMark className="signin-brand-mark" width={54} height={42} />
          <span>SAARTHI</span>
        </Link>
        <div className="signin-header-actions">
          <ThemeSwitcher />
          <Link href="/home" className="signin-home-link">Back to home</Link>
        </div>
      </header>

      <section className="signin-content" aria-labelledby="signin-title">
        <h1 id="signin-title">{mode === "signin" ? "Sign in" : "Create account"}</h1>
        <p className="signin-description">
          {mode === "signin" ? "Continue to your workspace." : "Choose your role to get started."}
        </p>

        <div className="signin-card">
          {mode === "create" && (
            <div className="signin-role-picker" role="group" aria-label="Workspace role">
              {(["worker", "reviewer"] as const).map((option) => (
                <button key={option} type="button" aria-pressed={role === option}
                  className={role === option ? "is-active" : ""}
                  onClick={() => { setRole(option); setError(""); }}>
                  {option === "worker" ? "User" : "Reviewer"}
                </button>
              ))}
            </div>
          )}

          {mode === "create" && role === "reviewer" ? (
            <p className="signin-note" role="status">Reviewer accounts are provisioned by an administrator. Contact your administrator to create yours.</p>
          ) : <form onSubmit={mode === "signin" ? signIn : createAccount} className="signin-form">
            {mode === "create" && (
              <>
                <label htmlFor="signin-name">Name</label>
                <input
                  id="signin-name"
                  className="field"
                  autoComplete="name"
                  required
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </>
            )}

            <label htmlFor="signin-phone">Phone number</label>
            <input
              id="signin-phone"
              className="field"
              type="tel"
              inputMode="tel"
              autoComplete="tel"
              required
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
            />

            <label htmlFor="signin-password">Password</label>
            <input
              id="signin-password"
              className="field"
              type="password"
              autoComplete={mode === "signin" ? "current-password" : "new-password"}
              minLength={mode === "create" ? 10 : undefined}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />

            {error && <p role="alert" className="signin-error">{error}</p>}
            <button type="submit" className="signin-submit" disabled={busy}>
              {busy ? "Please wait…" : mode === "signin" ? "Sign in" : "Create account"}
              <span aria-hidden="true">→</span>
            </button>
          </form>}
          <div className="signin-mode-link">
            {mode === "signin" ? "New to SAARTHI? " : "Already have an account? "}
            <button type="button" onClick={() => { setMode(mode === "signin" ? "create" : "signin"); setError(""); }}>
              {mode === "signin" ? "Create account" : "Sign in"}
            </button>
          </div>
          {mode === "create" && role === "worker" && <p className="signin-note">
            Use at least 10 characters for your password.
          </p>}
          {mode === "signin" && (
            <div className="signin-demo-footer">
              <span>Just exploring?</span>
              <button type="button" onClick={useDemo} disabled={busy}>Continue with demo →</button>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
