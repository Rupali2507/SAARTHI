"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api, friendlyError } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

export default function NewReviewerPage() {
  const account = useLoad<{ role: string }>("/auth/me");
  const [form, setForm] = useState({ name: "", phone: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setDone("");
    try {
      await api.post("/auth/reviewers", form);
      setDone(`Reviewer account created for ${form.name}.`);
      setForm({ name: "", phone: "", password: "" });
    } catch (problem) {
      setError(friendlyError(problem));
    }
    setBusy(false);
  }

  const field = (key: keyof typeof form, label: string, type: string, min: number, hint?: string) => (
    <label className="block text-sm font-medium">
      {label}
      <input
        className="field mt-1"
        type={type}
        required
        minLength={min}
        autoComplete={type === "password" ? "new-password" : "off"}
        value={form[key]}
        onChange={(event) => setForm({ ...form, [key]: event.target.value })}
      />
      {hint && <span className="text-muted">{hint}</span>}
    </label>
  );

  return (
    <main className="mx-auto max-w-md space-y-4 px-4 py-6">
      <Link href="/reviewer" className="tap inline-flex items-center text-brand underline">
        ← Reviewer dashboard
      </Link>
      <h1 className="text-2xl font-bold">New reviewer account</h1>

      {account.loading && <p className="text-muted">Loading…</p>}
      {!account.loading && account.data?.role !== "reviewer" && (
        <p className="card">
          Sign in as a reviewer to add accounts. <Link href="/login" className="text-brand underline">Sign in</Link>
        </p>
      )}

      {account.data?.role === "reviewer" && (
        <form onSubmit={submit} className="card space-y-3">
          {field("name", "Name", "text", 1)}
          {field("phone", "Phone number", "tel", 10, "10 to 15 digits")}
          {field("password", "Password", "password", 10, "At least 10 characters")}
          {error && (
            <p role="alert" className="text-danger">
              {error}
            </p>
          )}
          {done && (
            <p role="status" className="text-ok">
              {done}
            </p>
          )}
          <button type="submit" className="btn btn-primary w-full" disabled={busy}>
            {busy ? "Creating…" : "Create account"}
          </button>
        </form>
      )}
    </main>
  );
}