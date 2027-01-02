import { Suspense } from "react";
import WorkerProfile from "./worker-profile";

export default function WorkerPage() {
  return (
    <Suspense fallback={<p className="p-6 text-muted">Loading worker…</p>}>
      <WorkerProfile />
    </Suspense>
  );
}
