"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import type { TaskPackSummary, TaskSessionDetail } from "@/lib/api";
import { useLoad } from "@/lib/use-load";
import { useWakeLock } from "@/lib/use-wake-lock";

// Placeholder task screen. The real one-step-per-screen runner is built in Phase 1.
export default function TaskPage() {
  return (
    <Suspense fallback={<p className="px-4 py-6 text-muted">Loading task…</p>}>
      <TaskScreen />
    </Suspense>
  );
}

function TaskScreen() {
  const { id } = useParams<{ id: string }>();
  useWakeLock();

  const session = useLoad<TaskSessionDetail>(`/task-sessions/${id}`);
  const packs = useLoad<TaskPackSummary[]>("/task-packs/");

  if (session.error) {
    return (
      <main className="mx-auto max-w-xl space-y-3 px-4 py-6">
        <p role="alert" className="card border-danger text-danger">
          {session.error}
        </p>
        <Link href="/" className="btn">
          Back to home
        </Link>
      </main>
    );
  }

  const data = session.data;
  const title = packs.data?.find((pack) => pack.id === data?.task_pack_id)?.title ?? "Task";

  return (
    <main className="mx-auto max-w-xl space-y-4 px-4 py-6">
      <Link href="/" className="tap inline-flex items-center text-brand underline">
        ← Back
      </Link>

      {!data && <p className="text-muted">Loading task…</p>}

      {data && (
        <>
          <div className="flex items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">{title}</h1>
              <p className="text-muted">Task #{data.id}</p>
            </div>
            <StatusBadge status={data.status} />
          </div>

          <p className="card">
            Step progress: {data.progress.captured} of {data.progress.total} done. The guided checklist screen
            arrives in the next phase.
          </p>

          <ol className="space-y-2">
            {data.steps.map((step) => (
              <li key={step.step_id} className="card flex items-center justify-between gap-3">
                <span>
                  <span className="block font-semibold">{step.step_id}</span>
                  {step.locked && (
                    <span className="text-sm text-muted">Locked until {step.locked_by.join(", ")} is done</span>
                  )}
                </span>
                <span className="badge border-border">{step.state.replaceAll("_", " ")}</span>
              </li>
            ))}
          </ol>
        </>
      )}
    </main>
  );
}