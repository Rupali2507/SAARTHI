import { STATUS_LABELS } from "@/lib/api";

const LOOK: Record<string, string> = {
  created: "bg-info-soft text-foreground border-border",
  in_progress: "bg-warn-soft text-warn border-warn",
  blocked: "bg-danger-soft text-danger border-danger",
  ready_for_review: "bg-info-soft text-brand border-brand",
  submitted: "bg-ok-soft text-ok border-ok",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`badge ${LOOK[status] ?? "border-border"}`}>
      {STATUS_LABELS[status] ?? status}
    </span>
  );
}