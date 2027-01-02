"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import {
  STATUS_FILTERS,
  STATUS_LABELS,
  type AuthUser,
  type TaskPackSummary,
  type TaskSessionSummary,
  type Worker,
} from "@/lib/api";
import { useLoad } from "@/lib/use-load";

function formatTime(value: string | null) {
  // The server sends UTC without a marker.
  return value ? new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleString() : "Not started";
}

export default function ReviewerDashboard() {
  const router = useRouter();
  const account = useLoad<AuthUser>("/auth/me");
  const [filter, setFilter] = useState<string>("all");
  const sessions = useLoad<TaskSessionSummary[]>(
    filter === "all" ? "/task-sessions/" : `/task-sessions/?status=${filter}`,
  );
  const all = useLoad<TaskSessionSummary[]>("/task-sessions/");
  const workers = useLoad<Worker[]>("/workers/");
  const packs = useLoad<TaskPackSummary[]>("/task-packs/");
    const questions = useLoad<{ id: number; task_session_id: number; question: string }[]>(
    "/task-sessions/escalations/open",
  );
  const workerName = new Map((workers.data ?? []).map((w) => [w.id, w.name]));
  const packTitle = new Map((packs.data ?? []).map((p) => [p.id, p.title]));
  const rows = sessions.data ?? [];

  useEffect(() => {
    if (account.error) router.replace("/login");
    if (account.data?.role === "worker") router.replace("/workspace");
  }, [account.data, account.error, router]);

  if (account.error || !account.data || account.data.role !== "reviewer") {
    return <main className="app-page app-page-wide"><p className="text-muted">Opening reviewer workspace…</p></main>;
  }

  return (
    <main className="app-page app-page-wide space-y-5">
      <div>
        <p className="app-eyebrow">REVIEW WORKSPACE</p>
        <h1 className="text-2xl font-bold">Reviewer dashboard</h1>
        <p className="text-muted">Track field submissions, inspect task evidence, and open activity logs.</p>
        <Link href="/reviewer/new-account" className="btn btn-primary mt-3">
          + New reviewer account
        </Link>
      </div>

      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {["in_progress", "blocked", "ready_for_review", "submitted"].map((key) => (
          <div key={key} className="card">
            <dt className="text-sm text-muted">{STATUS_LABELS[key]}</dt>
            <dd className="font-mono text-2xl text-accent">
              {all.data ? all.data.filter((row) => row.status === key).length : "–"}
            </dd>
          </div>
        ))}
      </dl>
      {questions.data && questions.data.length > 0 && (
        <section className="card space-y-2">
          <h2 className="text-lg font-semibold">Questions waiting for you</h2>
          {questions.data.map((item) => (
            <p key={item.id}>
              <Link href={`/task/${item.task_session_id}`} className="text-brand underline">
                ⚑ Task #{item.task_session_id}: {item.question}
              </Link>
            </p>
          ))}
        </section>
      )}

      <section aria-labelledby="workers-title" className="space-y-2">
        <h2 id="workers-title" className="text-lg font-semibold">Field workers</h2>
        <ul className="grid gap-2 md:grid-cols-2">
          {(workers.data ?? [])
            .filter((w) => w.role === "worker")
            .map((w) => (
              <li key={w.id}>
                <Link href={`/reviewer/workers/${w.id}`} className="card flex justify-between gap-3">
                  <span className="font-semibold">{w.name}</span>
                  <span className="text-muted">{w.phone}</span>
                </Link>
              </li>
            ))}
        </ul>
      </section>

      <section aria-labelledby="review-queue-title" className="space-y-3">
      <h2 id="review-queue-title" className="text-lg font-semibold">Review queue</h2>
      <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((status) => (
          <button
            key={status}
            type="button"
            aria-pressed={filter === status}
            onClick={() => setFilter(status)}
            className={`btn ${filter === status ? "btn-primary" : ""}`}
          >
            {status === "all" ? "All" : STATUS_LABELS[status]}
          </button>
        ))}
      </div>

      {sessions.error && (
        <p role="alert" className="card border-danger text-danger">
          {sessions.error}
        </p>
      )}

      {!sessions.loading && !sessions.error && rows.length === 0 && (
        <p className="card text-muted">No sessions match this filter yet.</p>
      )}

      {rows.length > 0 && (
        <div className="card overflow-x-auto !p-0">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border text-muted">
              <tr>
                <th className="p-3">Task</th>
                <th className="p-3">Worker</th>
                <th className="p-3">Status</th>
                <th className="p-3">Started</th>
                <th className="p-3">Submitted</th>
                <th className="p-3">Audit</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id} className="border-b border-border last:border-0">
                  <td className="p-3">
                    <Link href={`/task/${row.id}`} className="font-semibold text-brand underline">
                      {packTitle.get(row.task_pack_id) ?? "Task"} #{row.id}
                    </Link>
                  </td>
                  <td className="p-3">{workerName.get(row.worker_id) ?? `Worker ${row.worker_id}`}</td>
                  <td className="p-3">
                    <StatusBadge status={row.status} />
                  </td>
                  <td className="p-3">{formatTime(row.started_at)}</td>
                  <td className="p-3">{row.completed_at ? formatTime(row.completed_at) : "—"}</td>
                  <td className="p-3">
                    <Link href={`/reviewer/audit/${row.id}`} className="text-brand underline">View log</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      </section>
    </main>
  );
}
