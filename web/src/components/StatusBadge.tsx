import { STATUS_LABELS } from "@/lib/api";

const LOOK: Record<string, [string, string]> = {
  created: ["○", "border-border text-muted"],
  in_progress: ["▶", "bg-info-soft text-accent"],
  blocked: ["!", "bg-warn-soft text-warn"],
  ready_for_review: ["◆", "bg-info-soft text-gold"],
  submitted: ["✓", "bg-ok-soft text-ok"],
};

export function StatusBadge({ status }: { status: string }) {
  const [icon, look] = LOOK[status] ?? ["•", "border-border"];
  return (
    <span className={`badge gap-1 ${look}`}>
      <span aria-hidden>{icon}</span>
      {STATUS_LABELS[status] ?? status}
    </span>
  );
}