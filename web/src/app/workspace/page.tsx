"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { api, STATUS_LABELS, type AuthUser, type TaskPackSummary, type TaskSessionSummary } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

export default function WorkerDashboard() {
  const router = useRouter();
  const account = useLoad<AuthUser>("/auth/me");

  useEffect(() => {
    if (account.error) router.replace("/login");
    if (account.data?.role === "reviewer") router.replace("/reviewer");
  }, [account.data, account.error, router]);

  if (account.error) {
    return <main className="app-page app-page-dashboard"><p className="card">Opening sign in…</p></main>;
  }
  if (!account.data || account.data.role !== "worker") {
    return <main className="app-page app-page-dashboard"><p className="text-muted">Loading your workspace…</p></main>;
  }

  return <Dashboard account={account.data} />;
}

function Dashboard({ account }: { account: AuthUser }) {
  const router = useRouter();
  const packs = useLoad<TaskPackSummary[]>("/task-packs/");
  const sessions = useLoad<TaskSessionSummary[]>(`/task-sessions/worker/${account.id}`);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState("all");

  const packList = packs.data ?? [];
  const visiblePacks = [...new Map(
    packList.map((pack) => [`${pack.pack_id}@${pack.version}`, pack]),
  ).values()];
  const packById = new Map(packList.map((pack) => [pack.id, pack]));
  const mySessions = [...(sessions.data ?? [])].sort((a, b) => b.id - a.id);
  const unfinished = mySessions.find((item) => item.status !== "submitted");

  async function startYourTask() {
    setBusy(true);
    setMessage("");
    try {
      const created = await api.post<{ id: number }>("/task-packs/start-upload");
      router.push(`/task/${created.id}?upload=1`);
    } catch (problem) {
      setMessage((problem as Error).message);
      setBusy(false);
    }
  }

  async function startTask(pack: TaskPackSummary) {
    setBusy(true);
    setMessage("");
    try {
      const session = await api.post<{ id: number }>("/task-sessions/", {
        worker_id: account.id,
        pack_id: pack.pack_id,
        version: pack.version,
      });
      router.push(`/task/${session.id}`);
    } catch (problem) {
      setMessage((problem as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="app-page app-page-dashboard space-y-7">
      <div>
        <p className="app-eyebrow">FIELD WORKSPACE</p>
        <h1 className="text-2xl font-semibold">Hello, {account.name}</h1>
        <p className="mt-1 text-muted">Your tasks and checklists are kept in your workspace.</p>
      </div>

      {message && <p role="alert" className="card border-danger text-danger">{message}</p>}

      <section aria-labelledby="packs-title" className="space-y-3">
        <div className="flex items-center justify-between gap-3">
          <h2 id="packs-title" className="text-lg font-semibold">Start a task</h2>
          {(visiblePacks.length > 0 || mySessions.length > 0) && (
            <button type="button" className="btn btn-primary" disabled={busy} onClick={startYourTask}>
              {busy ? "Opening…" : "Upload a task list"}
            </button>
          )}
        </div>

        {packs.error && <p role="alert" className="text-danger">{packs.error}</p>}
        {!packs.loading && !packs.error && visiblePacks.length === 0 && (
          <div className="card space-y-3">
            <p className="text-muted">There are no tasks in your workspace yet.</p>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={startYourTask}>
              {busy ? "Opening…" : "Start your task →"}
            </button>
          </div>
        )}

        <ul className="space-y-2">
          {visiblePacks.map((pack) => (
            <li key={pack.id} className="card flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold">{pack.title}</p>
                <p className="text-sm text-muted">{pack.pack_id} · version {pack.version}</p>
              </div>
              <button type="button" className="btn btn-primary" disabled={busy} onClick={() => startTask(pack)}>
                Start task
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="sessions-title" className="space-y-3">
        <h2 id="sessions-title" className="text-lg font-semibold">Your tasks</h2>
        {sessions.error && <p role="alert" className="text-danger">{sessions.error}</p>}
        {!sessions.loading && !sessions.error && mySessions.length === 0 && (
          <p className="card text-muted">Your first task will appear here after you upload a checklist.</p>
        )}
        {mySessions.length > 0 && (
          <div role="group" aria-label="Filter tasks" className="flex gap-2 overflow-x-auto">
            {["all", "in_progress", "blocked", "submitted"].map((key) => (
              <button
                key={key}
                type="button"
                aria-pressed={filter === key}
                className={`btn shrink-0 text-sm ${filter === key ? "btn-primary" : ""}`}
                onClick={() => setFilter(key)}
              >
                {key === "all" ? "All" : STATUS_LABELS[key]} ({mySessions.filter((item) => key === "all" || item.status === key).length})
              </button>
            ))}
          </div>
        )}
        <ul className="space-y-3">
          {mySessions
            .filter((item) => filter === "all" || item.status === filter)
            .map((item) => (
              <li key={item.id} className={`card space-y-3 ${item.id === unfinished?.id ? "!border-accent" : ""}`}>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-mono text-xs text-muted">TSK-{item.id}</p>
                    <p className="font-semibold">{packById.get(item.task_pack_id)?.title ?? "Task"}</p>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
                <Link href={`/task/${item.id}`} className={`btn w-full ${item.status === "submitted" ? "" : "btn-primary"}`}>
                  {item.status === "submitted" ? "View task" : "Continue task →"}
                </Link>
              </li>
            ))}
        </ul>
      </section>
    </main>
  );
}
