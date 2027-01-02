"use client";

import { ObservationConflict, type SaidSeen } from "@/components/ObservationConflict";
import { SourceChip } from "@/components/SourceChip";
import type { EvidenceRow } from "@/lib/phase5";
import { useLoad } from "@/lib/use-load";
import { useState } from "react";
import { api, friendlyError } from "@/lib/api";
type Validation = {
  readiness: { status: string; confirmed_percent: number; note: string };
  summary: { pass: number; fail: number; cannot_evaluate: number };
  rules: {
    rule_id: string;
    label: string;
    result: "pass" | "fail" | "cannot_evaluate";
    value: string | null;
    message: string | null;
    description: string | null;
    evidence_ids: number[];
    inputs: { field_id: string; label: string; value: string | null }[];
  }[];
  observations: SaidSeen[];
  unreadable: { evidence_id: number; step_id: string | null; reason: string; retaken: boolean; labels: string[] }[];
  calculations: {
    calculation_id: string;
    label: string;
    formula: string;
    inputs: { name: string; value: string | null }[];
    result: number | null;
    unit: string | null;
  }[];
  contradictions: {
    field_id: string;
    label: string;
    sides: { value: string; evidence_ids: number[] }[];
  }[];
  missing: { kind: string; id: string; detail: string | null }[];
};
type Escalation = { id: number; question: string; status: string; response: string | null };

// A symbol and a word, so meaning never depends on colour alone.
const LOOK = {
  pass: { symbol: "✓", label: "Within rule", tone: "bg-ok-soft text-ok" },
  fail: { symbol: "!", label: "Outside rule", tone: "bg-danger-soft text-danger" },
  cannot_evaluate: { symbol: "?", label: "Cannot check", tone: "bg-warn-soft text-warn" },
};

const MISSING_KIND: Record<string, string> = {
  field: "Value needed",
  photo: "Photo needed",
  waived: "Photo not captured",
  no_evidence: "No evidence",
  unconfirmed: "Confirmation needed",
  not_observed: "Not observed",
  skipped_step: "Step skipped",
};

/** What the pack's rules say about the recorded values, and what is still open. */
export function ResultsPanel({
  sessionId,
  refresh,
  isReviewer = false,
}: {
  sessionId: number;
  refresh: number;
  isReviewer?: boolean;
}) {
  const questions = useLoad<Escalation[]>(`/task-sessions/${sessionId}/escalations?r=${refresh}`);
  const [version, setVersion] = useState(0);
  const { data, error } = useLoad<Validation>(`/task-sessions/${sessionId}/validation?r=${refresh}.${version}`);
  const evidence = useLoad<EvidenceRow[]>(`/task-sessions/${sessionId}/evidence?r=${refresh}`);
  const rows = new Map((evidence.data ?? []).map((row) => [row.id, row]));

  if (error) return <p role="alert" className="text-danger">{error}</p>;
  if (!data) return <p className="text-muted">Checking…</p>;

  return (
    <section aria-label="Check results" className="space-y-3">
      <div className="card space-y-1">
        <p className="text-lg font-semibold">{data.readiness.status}</p>
        <p>{data.readiness.confirmed_percent}% of required values confirmed</p>
        <p className="text-sm text-muted">{data.readiness.note}</p>
      </div>
      <h2 className="text-lg font-semibold">Rules</h2>
      {data.rules.length === 0 && <p className="text-muted">This task has no rules.</p>}
      {data.rules.map((rule) => (
        <div key={rule.rule_id} className="card space-y-1">
          <div className="flex items-start justify-between gap-2">
            <span>{rule.description}</span>
            <span className={`badge whitespace-nowrap ${LOOK[rule.result].tone}`}>
              {LOOK[rule.result].symbol} {LOOK[rule.result].label}
            </span>
          </div>
          <p className="text-sm">
            {rule.inputs.map((i) => `${i.label}: ${i.value ?? "no value"}`).join(" · ")}
          </p>
          {rule.message && <p className="text-sm text-danger">{rule.message}</p>}
          <p className="font-mono text-xs text-muted">{rule.rule_id}</p>
          <div className="flex flex-wrap gap-2">
            {rule.evidence_ids.map((id) => (
              <SourceChip key={id} evidenceId={id} evidence={rows.get(id)} />
            ))}
          </div>
        </div>
      ))}

      {data.calculations.map((item) => (
        <div key={item.calculation_id} className="card space-y-1">
          <p>{item.label}: <strong>{item.result ?? "cannot calculate"}</strong> {item.result !== null && item.unit}</p>
          <p className="font-mono text-xs text-muted">
            {item.formula} · {item.inputs.map((i) => `${i.name} = ${i.value ?? "?"}`).join(", ")}
          </p>
        </div>
      ))}

      {data.contradictions.length > 0 && <h2 className="text-lg font-semibold">Values that differ</h2>}
      {data.contradictions.map((item) => (
        <div key={item.field_id} className="card space-y-1">
          <p className="font-medium">≠ {item.label}</p>
          <ul>
            {item.sides.map((side) => (
              <li key={side.value}>
                {side.value} <span className="text-sm text-muted">(evidence #{side.evidence_ids.join(", #")})</span>
              </li>
            ))}
          </ul>
        </div>
      ))}

      {data.observations.length > 0 && <h2 className="text-lg font-semibold">Notes and photos that differ</h2>}
      {data.observations.map((item) => (
        <div key={item.key} className="card space-y-2">
          <ObservationConflict sessionId={sessionId} item={item} closed={isReviewer}
            onChanged={() => setVersion((n) => n + 1)} />
        </div>
      ))}

      {data.unreadable.length > 0 && <h2 className="text-lg font-semibold">Unreadable evidence</h2>}
      <ul className="space-y-1">
        {data.unreadable.map((item) => (
          <li key={item.evidence_id}>
            <strong>{item.labels.join(", ") || item.step_id || "Evidence"} (#{item.evidence_id}):</strong> {item.reason}
            {item.retaken && <span className="text-muted"> (a later capture was accepted)</span>}
          </li>
        ))}
      </ul>

      {data.missing.length > 0 && <h2 className="text-lg font-semibold">Still open</h2>}
      <ul className="space-y-1">
        {data.missing.map((item, i) => (
          <li key={i}>
            <strong>{MISSING_KIND[item.kind] ?? item.kind}:</strong> {item.detail}
          </li>
        ))}
      </ul>
            {questions.data && questions.data.length > 0 && (
        <>
          <h2 className="text-lg font-semibold">Questions for a reviewer</h2>
          {questions.data.map((item) => (
            <div key={item.id} className="card space-y-1">
              <p>⚑ {item.question}</p>
              {isReviewer && item.status === "open" && (
                <ReplyForm sessionId={sessionId} id={item.id} onSent={questions.reload} />
              )}
            </div>
          ))}
        </>
      )}
    </section>
  );
}
function ReplyForm({ sessionId, id, onSent }: { sessionId: number; id: number; onSent: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post(`/task-sessions/${sessionId}/escalations/${id}/reply`, { response: text });
      onSent();
    } catch (failure) {
      setError(friendlyError(failure));
    }
    setBusy(false);
  }

  return (
    <form onSubmit={send} className="space-y-2">
      <input className="field" aria-label="Your reply" value={text} onChange={(event) => setText(event.target.value)} />
      <button type="submit" className="btn btn-primary" disabled={busy || !text.trim()}>
        Send reply
      </button>
      {error && <p role="alert" className="text-danger">{error}</p>}
    </form>
  );
}