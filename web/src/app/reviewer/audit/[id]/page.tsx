import { Suspense } from "react";
import AuditContent from "./audit-content";

export default function AuditPage() {
  return (
    <Suspense fallback={<p className="p-6 text-muted">Loading audit log...</p>}>
      <AuditContent />
    </Suspense>
  );
}