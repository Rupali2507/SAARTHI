"use client";

import { useState } from "react";
import { api, friendlyError, type FieldRead } from "@/lib/api";
import { useDraft } from "@/lib/use-draft";
import { useLoad } from "@/lib/use-load";
import { FieldExtras } from "@/components/FieldExtras";
/** The details the task pack asks for (equipment id, voltage ...). */
export function FieldsForm({
  sessionId,
  closed,
  onSaved,
  refresh,
}: {
  sessionId: number;
  closed: boolean;
  onSaved: () => void;
  refresh:number;
}) {
  const fields = useLoad<FieldRead[]>(`/task-sessions/${sessionId}/fields?r=${refresh}`);
  if (fields.error) {
    return <p className="text-danger">{fields.error}</p>;
  }
  if (!fields.data) {
    return <p className="text-muted">Loading details…</p>;
  }

  return (
    <div className="space-y-3">
      {fields.data.map((field) => (
        <FieldRow
          key={`${field.field_id}-${field.version ?? 0}`}
          sessionId={sessionId}
          field={field}
          closed={closed}
          onSaved={() => {
            fields.reload();
            onSaved();
          }}
        />
      ))}
    </div>
  );
}

function FieldRow({
  sessionId,
  field,
  closed,
  onSaved,
}: {
  sessionId: number;
  field: FieldRead;
  closed: boolean;
  onSaved: () => void;
}) {
  const saved = field.value ?? "";
  const [draft, setDraft, clearDraft] = useDraft(`saarthi.draft.${sessionId}.${field.field_id}`, saved);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const isNumber = field.type === "number";
  const changed = draft.trim() !== saved;

  async function save() {
    const value = draft.trim();
    if (!value) {
      setError(`${field.label} cannot be empty.`);
      return;
    }
    if (isNumber && !Number.isFinite(Number(value))) {
      setError(`${field.label} must be a number.`);
      return;
    }

    setSaving(true);
    setError("");
    try {
      await api.put(`/task-sessions/${sessionId}/fields/${field.field_id}`, {
        value,
        source_type: "manual",
      });
      clearDraft();
      onSaved();
    } catch (problem) {
      setError(friendlyError(problem));
    }
    setSaving(false);
  }

  const inputId = `field-${field.field_id}`;

  return (
    <div className="card space-y-2">
      <label htmlFor={inputId} className="block font-medium">
        {field.label}
        {field.required && (
          <span className="text-danger" aria-label="required">
            {" "}
            *
          </span>
        )}
        {field.unit && <span className="font-normal text-muted"> ({field.unit})</span>}
      </label>

      <div className="flex gap-2">
        <input
          id={inputId}
          className="field"
          value={draft}
          inputMode={isNumber ? "decimal" : "text"}
          disabled={closed}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${inputId}-error` : undefined}
          onChange={(event) => {
            setDraft(event.target.value);
            setError("");
          }}
        />
        <button type="button" className="btn btn-primary" disabled={closed || saving || !changed} onClick={save}>
          Save
        </button>
      </div>

      {error && (
        <p id={`${inputId}-error`} role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
      {!error && field.value !== null && !changed && (
        <p className="text-sm text-ok">Saved · entered by hand</p>
      )}
      {!error && changed && draft.trim() !== "" && (
        <p className="text-sm text-muted">Not saved yet. Your typing is kept on this phone.</p>
      )}
      <FieldExtras sessionId={sessionId} field={field} closed={closed} onChanged={onSaved} />
    </div>
  );
}