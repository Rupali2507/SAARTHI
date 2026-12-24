"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense } from "react";
import { TaskRunner } from "@/components/TaskRunner";
import type { TaskPackSummary, TaskSessionDetail } from "@/lib/api";
import { useLoad } from "@/lib/use-load";
import { useWakeLock } from "@/lib/use-wake-lock";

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

  if (session.error && !session.data) {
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
        ← All tasks
      </Link>

      {!data && <p className="text-muted">Loading task…</p>}
      {data && <TaskRunner data={data} title={title} onChanged={session.reload} />}
    </main>
  );
}