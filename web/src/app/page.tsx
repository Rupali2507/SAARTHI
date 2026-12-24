"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { WorkerPicker } from "@/components/WorkerPicker";
import { api, type TaskPackSummary, type TaskSessionSummary, type Worker } from "@/lib/api";
import { updateSettings, useSettings } from "@/lib/settings";
import { useLoad } from "@/lib/use-load";

export default function WorkerDashboard() {
  const { workerId } = useSettings();
  if (workerId === null) return <WorkerPicker />;
  return <Dashboard workerId={workerId} />;
}

function Dashboard({ workerId }: { workerId: number }) {
  const router = useRouter();
  const workers = useLoad<Worker[]>("/workers/");
  const packs = useLoad<TaskPackSummary[]>("/task-packs/");
  const sessions = useLoad<TaskSessionSummary[]>(`/task-sessions/worker/${workerId}`);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const worker = workers.data?.find((w) => w.id === workerId);
  const packList = packs.data ?? [];
  const packById = new Map(packList.map((pack) => [pack.id, pack]));
  const mySessions = [...(sessions.data ?? [])].sort((a, b) => b.id - a.id);
  const unfinished = mySessions.find((item) => item.status !== "submitted");
  async function startTask(pack: TaskPackSummary) {
    setBusy(true);
    setMessage("");
    try {
      const session = await api.post<{ id: number }>("/task-sessions/", {
        worker_id: workerId,
        pack_id: pack.pack_id,
        version: pack.version,
      });
      router.push(`/task/${session.id}`);
    } catch (problem) {
      setMessage((problem as Error).message);
      setBusy(false);
    }
  }

  async function loadSamplePacks() {
    setBusy(true);
    setMessage("");
    try {
      await api.post("/task-packs/load");
      packs.reload();
    } catch (problem) {
      setMessage((problem as Error).message);
    }
    setBusy(false);
  }

  return (
    <main className="mx-auto max-w-xl space-y-6 px-4 py-6">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">Hello{worker ? `, ${worker.name}` : ""}</h1>
        <button type="button" className="btn" onClick={() => updateSettings({ workerId: null })}>
          Switch
        </button>
      </div>

      {message && (
        <p role="alert" className="card border-danger text-danger">
          {message}
        </p>
      )}
      {unfinished && (
        <Link href={`/task/${unfinished.id}`} className="btn btn-primary w-full">
          Continue task: {packById.get(unfinished.task_pack_id)?.title ?? `Task #${unfinished.id}`}
        </Link>
      )}
      <section aria-labelledby="packs-title" className="space-y-3">
        <h2 id="packs-title" className="text-lg font-semibold">
          Start a task
        </h2>
        {packs.error && <p className="text-danger">{packs.error}</p>}
        {!packs.loading && !packs.error && packList.length === 0 && (
          <div className="card space-y-3">
            <p>No task packs are loaded yet.</p>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={loadSamplePacks}>
              Load sample packs
            </button>
          </div>
        )}
        <ul className="space-y-2">
          {packList.map((pack) => (
            <li key={pack.id} className="card flex items-center justify-between gap-3">
              <div>
                <p className="font-semibold">{pack.title}</p>
                <p className="text-sm text-muted">
                  {pack.pack_id} · version {pack.version}
                </p>
              </div>
              <button type="button" className="btn btn-primary" disabled={busy} onClick={() => startTask(pack)}>
                Start task
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="sessions-title" className="space-y-3">
        <h2 id="sessions-title" className="text-lg font-semibold">
          Your tasks
        </h2>
        {sessions.error && <p className="text-danger">{sessions.error}</p>}
        {!sessions.loading && !sessions.error && mySessions.length === 0 && (
          <p className="card text-muted">You have not started any task yet. Pick one above to begin.</p>
        )}
        <ul className="space-y-2">
          {mySessions.map((item) => (
            <li key={item.id}>
              <Link href={`/task/${item.id}`} className="card flex items-center justify-between gap-3">
                <span>
                  <span className="block font-semibold">
                    {packById.get(item.task_pack_id)?.title ?? "Task"}
                  </span>
                  <span className="text-sm text-muted">Task #{item.id}</span>
                </span>
                <StatusBadge status={item.status} />
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}