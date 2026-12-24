"use client";

import { useState } from "react";
import { api, friendlyError, type FieldRead } from "@/lib/api";
import type { Evidence, Observation } from "@/lib/phase2-types";
import { useLoad } from "@/lib/use-load";

const STATUS: Record<string, string> = {
  confirmed: "✓ Confirmed",
  unverified: "? Unverified",
  not_observed: "⊘ Not observed",
  missing: "○ Missing",
  conflicting: "! Conflicting",
};

/** Status, "not observed" and the evidence behind one field. */
export function FieldExtras({
  sessionId,
  field,
  closed,
  onChanged,
}: {
  sessionId: number;
  field: FieldRead;
  closed: boolean;
  onChanged: () => void;
}) {
  const [panel, setPanel] = useState<"none" | "reason" | "evidence">("none");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function markNotObserved() {
    setBusy(true);
    setError("");
    try {
      await api.post(`/task-sessions/${sessionId}/fields/${field.field_id}/not-observed`, { reason });
      setPanel("none");
      onChanged();
    } catch (problem) {
      setError(friendlyError(problem));
    }
    setBusy(false);
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="badge border-border">
          {field.status ? (STATUS[field.status] ?? field.status) : "○ Not captured"}
        </span>
        {!closed && (
          <button type="button" className="btn text-sm" onClick={() => setPanel(panel === "reason" ? "none" : "reason")}>
            Not observed
          </button>
        )}
        {field.status && (
          <button
            type="button"
            className="btn text-sm"
            aria-expanded={panel === "evidence"}
            onClick={() => setPanel(panel === "evidence" ? "none" : "evidence")}
          >
            Evidence
          </button>
        )}
      </div>

      {field.reason && <p className="text-sm">Reason: {field.reason}</p>}

      {panel === "reason" && !closed && (
        <div className="flex gap-2">
          <input
            aria-label={`Why was ${field.label} not observed?`}
            placeholder="Why not? (3+ letters)"
            className="field"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <button type="button" className="btn btn-primary" disabled={busy || reason.trim().length < 3} onClick={markNotObserved}>
            Confirm
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}

      {panel === "evidence" && <History sessionId={sessionId} fieldId={field.field_id} />}
    </div>
  );
}

function History({ sessionId, fieldId }: { sessionId: number; fieldId: string }) {
  const history = useLoad<Observation[]>(`/task-sessions/${sessionId}/fields/${fieldId}/history`);
  const evidence = useLoad<Evidence[]>(`/task-sessions/${sessionId}/evidence`);

  const problem = history.error ?? evidence.error;
  if (problem) return <p className="text-sm text-danger">{problem}</p>;
  if (!history.data || !evidence.data) return <p className="text-sm text-muted">Loading evidence…</p>;

  const byId = new Map(evidence.data.map((row) => [row.id, row]));

  return (
    <ol className="space-y-2 text-sm">
      {history.data.map((item) => (
        <li key={item.id} className="rounded-lg border border-border p-2">
          <p className={item.superseded ? "text-muted line-through" : "font-medium"}>
            v{item.version}: {item.value ?? `Not observed (${item.reason})`}
          </p>
          {item.superseded && <p className="text-muted">Superseded</p>}
          {item.evidence_ids.map((id) => {
            const row = byId.get(id);
            return (
              <p key={id} className="break-all text-muted">
                Evidence #{id}
                {row && ` · ${row.type} · ${row.capture_method} · “${row.content}” · ${row.sha256?.slice(0, 12)}…`}
              </p>
            );
          })}
        </li>
      ))}
    </ol>
  );
}