"use client";

import { useState } from "react";
import { api, friendlyError } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

type Report = {
  contradictions: { field_id: string; label: string; sides: { value: string; evidence_ids: number[]; suggested: boolean }[] }[];
  observations: { step_id: string; word: string; said: { evidence_id: number }; seen: { evidence_id: number } }[];
};

/** SAARTHI asks the worker to settle values that disagree. */
export function ContradictionPrompt({ sessionId, refresh, closed, onChanged }: { sessionId: number; refresh: number; closed: boolean; onChanged: () => void }) {
  const report = useLoad<Report>(`/task-sessions/${sessionId}/validation?r=${refresh}`);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");

  async function keep(fieldId: string, value: string) {
    setError("");
    try {
      await api.post(`/task-sessions/${sessionId}/contradictions/${fieldId}/resolve`, { value, reason });
      setReason("");
      onChanged();
    } catch (problem) {
      setError(friendlyError(problem));
    }
  }

  const item = report.data?.contradictions[0];
  const seen = report.data?.observations[0];
  if (!item && !seen) return null;

  return (
    <div role="alert" className="card space-y-2">
      {seen && (
        <p>
          You said there is no {seen.word} (evidence #{seen.said.evidence_id}), but a photo suggests one (evidence #{seen.seen.evidence_id}).
          Please check and take a new photo or note.
        </p>
      )}
      {item && (
        <>
          <p>I have different values for {item.label}. Which is right? You can also take a new photo.</p>
          {!closed && (
            <>
              <input className="field" aria-label="Reason" placeholder="Why? (3+ letters)" value={reason} onChange={(event) => setReason(event.target.value)} />
              <div className="flex flex-wrap gap-2">
                {item.sides.map((side) => (
                  <button key={side.value} type="button" className={`btn ${side.suggested ? "btn-primary" : ""}`} disabled={reason.trim().length < 3} onClick={() => keep(item.field_id, side.value)}>
                    {side.value} · #{side.evidence_ids.join(", #")}
                  </button>
                ))}
              </div>
            </>
          )}
        </>
      )}
      {error && <p className="text-danger">{error}</p>}
    </div>
  );
}
