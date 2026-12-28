"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { BrandMark } from "@/components/BrandMark";
import { TaskListStart } from "@/components/TaskListStart";
import { TaskRunner } from "@/components/TaskRunner";
import type { AuthUser, TaskPackSummary, TaskSessionDetail, Worker } from "@/lib/api";
import { useLoad } from "@/lib/use-load";
import { useWakeLock } from "@/lib/use-wake-lock";
import "./task.css";

export default function TaskPage() {
  return (
    <Suspense fallback={<p className="px-4 py-6 text-muted">Loading task…</p>}>
      <TaskScreen />
    </Suspense>
  );
}

function TaskScreen() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const searchParams = useSearchParams();
  useWakeLock();

  const session = useLoad<TaskSessionDetail>(`/task-sessions/${id}`);
  const account = useLoad<AuthUser>("/auth/me");
  const packs = useLoad<TaskPackSummary[]>("/task-packs/");
  const workers = useLoad<Worker[]>(
    session.data?.status === "created" || session.data?.status === "submitted"
      ? "/workers/"
      : null,
  );

  if (session.error && !session.data) {
    return (
      <main className="mx-auto max-w-xl space-y-3 px-4 py-6">
        <p role="alert" className="card border-danger text-danger">
          {session.error}
        </p>
        <Link href="/workspace" className="btn">
          Back to home
        </Link>
      </main>
    );
  }

  const data = session.data;
  const currentPack = packs.data?.find((pack) => pack.id === data?.task_pack_id);
  const title = currentPack?.title ?? "Task";
  const workerName = workers.data?.find((worker) => worker.id === data?.worker_id)?.name;

  if (data && (packs.loading || account.loading)) {
    return <main className="task-theme"><p className="p-4 text-muted">Loading task…</p></main>;
  }

  const isReviewer = account.data?.role === "reviewer";
  const canStartFromUpload = !isReviewer && (data?.status === "created" || data?.status === "submitted");
  if (
    canStartFromUpload &&
    !currentPack?.pack_id.startsWith("uploaded_") &&
    searchParams.get("view") !== "1"
  ) {
    return (
      <TaskListStart
        sessionId={data.id}
        workerName={workerName}
        existingTaskHref={data.status === "submitted" ? `/task/${data.id}?view=1` : undefined}
        onUploaded={(uploaded) => {
          packs.reload();
          if (uploaded.id === data.id) session.reload();
          else router.replace(`/task/${uploaded.id}`);
        }}
      />
    );
  }

  return (
    <main className="task-theme">
      {!data && <p className="p-4 text-muted">Loading task…</p>}
      {data && (
        <div className="task-frame">
          <div className="task-brandline">
            <span className="task-brandline-title">
              <BrandMark className="task-brandline-mark" width={31} height={24} />
              <span>SAARTHI Task Runner</span>
            </span>
            <span className="task-brandline-tag">FIELD WORKSPACE</span>
          </div>
          <TaskRunner data={data} title={title} onChanged={session.reload} isReviewer={isReviewer} />
        </div>
      )}
    </main>
  );
}
