"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { api, type AuthUser } from "@/lib/api";

type Mode = "signin" | "create";

export function SignInPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("signin");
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
        <Link href="/home" className="signin-home-link">Back to home</Link>
      </header>

      <section className="signin-content" aria-labelledby="signin-title">
        <p className="app-eyebrow">WELCOME TO SAARTHI</p>
        <h1 id="signin-title">{mode === "signin" ? "Sign in" : "Create account"}</h1>
        <p className="signin-description">
          {mode === "signin" ? "Continue to your field workspace." : "Create your worker account to start a task."}
        </p>

        <div className="signin-card">
          <div className="signin-mode-switch" role="group" aria-label="Account action">
            <button type="button" className={mode === "signin" ? "is-active" : ""} onClick={() => { setMode("signin"); setError(""); }}>
              Sign in
            </button>
            <button type="button" className={mode === "create" ? "is-active" : ""} onClick={() => { setMode("create"); setError(""); }}>
              Create account
            </button>
          </div>

          {mode === "signin" && (
            <button type="button" className="signin-demo-button" onClick={useDemo} disabled={busy}>
              <span className="signin-avatar" aria-hidden="true">D</span>
              <span className="signin-demo-copy">
                <span className="signin-demo-label">DEMO</span>
                <strong>Continue with demo account</strong>
              </span>
              <span className="signin-profile-arrow" aria-hidden="true">→</span>
            </button>
          )}

          <form onSubmit={mode === "signin" ? signIn : createAccount} className="signin-form">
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
          </form>
          <p className="signin-note">
            {mode === "signin" ? "Reviewer accounts are provisioned by an administrator." : "Use at least 10 characters for your password."}
          </p>
        </div>
      </section>
    </main>
  );
}
