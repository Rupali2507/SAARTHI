"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import type { Review } from "@/components/ReviewNote";
import { StatusBadge } from "@/components/StatusBadge";
import { api, friendlyError } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

type Pack = { id: number; title: string; steps: string[] };
type Row = { id: number; title: string; status: string; review: Review };
type Profile = { name: string; phone: string; assigned: Pack[]; available: Pack[]; sessions: Row[] };

export default function WorkerProfile() {
  const { id } = useParams<{ id: string }>();
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [choice, setChoice] = useState("");
  const [list, setList] = useState("");
  const profile = useLoad<Profile>(`/reviewer/workers/${id}?r=${version}`);
  const data = profile.data;

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      setVersion((n) => n + 1);
    } catch (problem) {
      setError(friendlyError(problem));
    }
    setBusy(false);
  }

  function issue(file?: File) {
    const form = new FormData();
    if (file) form.append("file", file);
    else form.append("text", list);
    void run(async () => {
      await api.upload(`/reviewer/workers/${id}/tasklist`, form);
      setList("");
    });
  }

  return (
    <main className="app-page app-page-wide space-y-6">
      <Link href="/reviewer" className="text-brand underline">← Dashboard</Link>
      {(error || profile.error) && <p role="alert" className="card border-danger text-danger">{error || profile.error}</p>}
      {data && (
        <>
          <div>
            <h1 className="text-2xl font-bold">{data.name}</h1>
            <p className="text-muted">{data.phone}</p>
          </div>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Assigned tasks</h2>
            {data.assigned.length === 0 && <p className="card text-muted">No task assigned yet.</p>}
            {data.assigned.map((pack) => (
              <details key={pack.id} className="card">
                <summary className="font-semibold">{pack.title} · {pack.steps.length} steps</summary>
                <ol className="my-2 list-decimal pl-5">
                  {pack.steps.map((step, i) => <li key={i}>{step}</li>)}
                </ol>
                <button type="button" className="btn" disabled={busy} onClick={() => run(() => api.delete(`/reviewer/workers/${id}/packs/${pack.id}`))}>
                  Remove assignment
                </button>
              </details>
            ))}

            <div className="flex gap-2">
              <select className="field" aria-label="Task to assign" value={choice} onChange={(e) => setChoice(e.target.value)}>
                <option value="">Choose a task…</option>
                {data.available.map((pack) => <option key={pack.id} value={pack.id}>{pack.title}</option>)}
              </select>
              <button type="button" className="btn btn-primary" disabled={busy || !choice} onClick={() => run(async () => { await api.put(`/reviewer/workers/${id}/packs/${choice}`, {}); setChoice(""); })}>
                Assign
              </button>
            </div>

            <div className="card space-y-2">
              <h3 className="font-semibold">Issue a new task list</h3>
              <textarea className="field" rows={5} aria-label="Task steps, one per line" placeholder="One step per line" value={list} onChange={(e) => setList(e.target.value)} />
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" className="btn btn-primary" disabled={busy || !list.trim()} onClick={() => issue()}>
                  {busy ? "Working…" : "Create and assign"}
                </button>
                <input type="file" aria-label="Or upload a task list" accept=".pdf,.docx,.txt,.md,.csv,.png,.jpg,.jpeg" disabled={busy} onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) issue(file); }} />
              </div>
            </div>
          </section>

          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Activity history</h2>
            {data.sessions.length === 0 && <p className="card text-muted">No activity yet.</p>}
            {data.sessions.map((row) => (
              <SessionCard key={row.id} row={row} busy={busy} onReview={(decision, comment) => run(() => api.post(`/reviewer/sessions/${row.id}/review`, { decision, comment }))} />
            ))}
          </section>
        </>
      )}
    </main>
  );
}

function SessionCard({ row, busy, onReview }: { row: Row; busy: boolean; onReview: (decision: string, comment: string) => void }) {
  const [comment, setComment] = useState("");
  return (
    <article className="card space-y-2">
      <div className="flex justify-between gap-3">
        <p className="font-semibold">{row.title} #{row.id}</p>
        <StatusBadge status={row.status} />
      </div>
      <p className="flex gap-4">
        <Link className="text-brand underline" href={`/task/${row.id}`}>Status and evidence</Link>
        <Link className="text-brand underline" href={`/reviewer/audit/${row.id}`}>Audit log</Link>
      </p>
      {row.review && <p className="text-sm">Last review: {row.review.decision.replace("_", " ")}. {row.review.comment}</p>}
      {row.status === "submitted" && (
        <>
          <input className="field" aria-label="Review comment" placeholder="Comment (needed to ask for changes)" value={comment} onChange={(e) => setComment(e.target.value)} />
          <div className="flex gap-2">
            <button type="button" className="btn btn-primary" disabled={busy} onClick={() => onReview("accepted", comment)}>Accept record</button>
            <button type="button" className="btn" disabled={busy || comment.trim().length < 3} onClick={() => onReview("needs_changes", comment)}>Ask for changes</button>
          </div>
        </>
      )}
    </article>
  );
}
