"use client";

import { EvidenceGallery } from "@/components/EvidenceGallery";
import type { Item } from "@/components/EvidenceViewer";
import type { FieldRead, TimelineEntry } from "@/lib/api";

function activityLabel(entry: TimelineEntry) {
  const transition = entry.description.match(/:\s*(pending|active|captured|skipped_with_reason|needs_attention)\s*(?:→|->)\s*(pending|active|captured|skipped_with_reason|needs_attention)/);
  if (transition) {
    const labels: Record<string, string> = {
      pending: "Step returned to the checklist",
      active: transition[1] === "pending" ? "Step started" : "Step reopened",
      captured: "Step marked complete",
      skipped_with_reason: "Step skipped with a reason",
      needs_attention: "Step marked for attention",
    };
    return labels[transition[2]];
  }
  const intents: Record<string, string> = {
    repeat: "Asked to repeat the instructions",
    "what is needed": "Asked what was needed",
    "i don't know": "Indicated they needed help",
    "that was wrong": "Reported that something was wrong",
    "go back": "Asked to go back",
  };
  return intents[entry.description.trim().toLowerCase()] ??
    entry.description.replace(/^step_\d+:\s*/, "").replace(/_/g, " ");
}

function activityTime(value: string) {
  const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export function StepRecord({
  sessionId, stepId, evidence, activity, fields, closed, refresh, onChanged, title, children,
}: {
  sessionId: number;
  stepId: string;
  evidence: Item[];
  activity: TimelineEntry[];
  fields: FieldRead[];
  closed: boolean;
  refresh: number;
  onChanged: () => void;
  title: string;
  children?: React.ReactNode;
}) {
  const files = evidence.filter((item) => item.step_id === stepId);
  const events = activity.filter((entry) => entry.step_id === stepId);
  const ids = new Set(files.map((item) => item.id));
  const values = fields.filter((field) => field.evidence_ids.some((id) => ids.has(id)));
  return (
    <article className="task-step-record card space-y-3">
      <h3 className="font-semibold">{title}</h3>
      <p className="text-sm text-muted">{files.length} files · {events.length} events</p>
      <div className="space-y-3">
        {children}
        {(!closed || files.length > 0) && (
          <EvidenceGallery sessionId={sessionId} stepId={stepId} items={evidence}
            closed={closed} readOnly={closed} refresh={refresh} onChanged={onChanged} />
        )}
        {values.length > 0 && (
          <section className="space-y-2">
            <h3 className="font-semibold">Recorded values</h3>
            {values.map((field) => (
              <p key={field.field_id} className="rounded-lg border border-border p-2 text-sm">
                {field.label} · {field.value ?? field.reason ?? "No value"}{field.value && field.unit ? ` ${field.unit}` : ""}
                {field.status ? ` · ${field.status}` : ""}
              </p>
            ))}
          </section>
        )}
        {events.length > 0 && (
          <section className="space-y-2">
            <h3 className="font-semibold">Step activity</h3>
            <ol className="task-activity-list">
              {events.map((entry) => (
                <li key={entry.id}>
                  <span className="task-activity-dot" aria-hidden="true" />
                  <div>
                  <p className="font-medium">{activityLabel(entry)}</p>
                  <p className="text-xs text-muted">
                    {activityTime(entry.created_at)} · {entry.actor.startsWith("worker:") ? "Field worker" : entry.actor === "copilot" ? "SAARTHI" : entry.actor}
                  </p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        )}
        {!files.length && !events.length && !values.length && <p className="text-sm text-muted">No evidence or activity yet.</p>}
      </div>
    </article>
  );
}
