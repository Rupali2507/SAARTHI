"use client";

import { useState } from "react";
import type { Item } from "@/components/EvidenceViewer";
import { api, friendlyError, type FieldRead, type StepStatus } from "@/lib/api";

export function chatTime(value: string | null | undefined) {
  if (!value) return "";
  const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export function ChatStepRecords({ sessionId, step, files, fields, editable, onChanged, unassignedOnly = false }: {
  sessionId: number;
  step: StepStatus;
  files: Item[];
  fields: FieldRead[];
  editable: boolean;
  onChanged: () => void;
  unassignedOnly?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const ownFiles = files.filter((item) => unassignedOnly ? !item.step_id : item.step_id === step.step_id);
  const ids = new Set(ownFiles.map((item) => item.id));
  const values = unassignedOnly ? [] : fields.filter((field) =>
    (step.field_ids?.includes(field.field_id) && (field.value !== null || field.status === "not_observed")) ||
    field.evidence_ids.some((id) => ids.has(id)));

  async function upload(file: File) {
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("step_id", step.step_id);
      form.append("kind", "document");
      await api.upload(`/task-sessions/${sessionId}/evidence/upload`, form);
      onChanged();
    } catch (problem) {
      setError(friendlyError(problem));
    } finally {
      setBusy(false);
    }
  }

  if (!values.length && !(editable && step.required_evidence_types.includes("document"))) return null;
  return (
    <div className="chat-step-records space-y-2">
      {values.map((field) => (
        <div key={field.field_id} className="chat-record">
          <div className="task-message-heading">
            <strong>{field.label}</strong>
            <time dateTime={field.updated_at ?? undefined}>{chatTime(field.updated_at)}</time>
          </div>
          <p>{field.value ?? field.reason ?? "Not observed"}{field.value && field.unit ? ` ${field.unit}` : ""}</p>
        </div>
      ))}
      {editable && step.required_evidence_types.includes("document") && (
        <label className="btn relative cursor-pointer">
          {busy ? "Uploading…" : "Upload document"}
          <input type="file" className="sr-only" accept="application/pdf,image/jpeg,image/png" disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) void upload(file);
            }} />
        </label>
      )}
      {error && <p role="alert" className="text-danger">{error}</p>}
    </div>
  );
}
