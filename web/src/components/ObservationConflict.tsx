"use client";

import { useState } from "react";
import { api, friendlyError } from "@/lib/api";

export type SaidSeen = {
  key: string;
  step_id: string;
  word: string;
  said: { evidence_id: number; text: string };
  seen: { evidence_id: number; text: string };
};

/** "You said there is no leak, the photo suggests one": the worker picks, with a reason. */
export function ObservationConflict({
  sessionId,
  item,
  closed,
  onChanged,
}: {
  sessionId: number;
  item: SaidSeen;
  closed: boolean;
  onChanged: () => void;
}) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");

  async function keep(side: "said" | "seen") {
    setError("");
    try {
      await api.post(`/task-sessions/${sessionId}/observation-conflicts/resolve`, {
        key: item.key,
        keep: side,
        reason,
      });
      setReason("");
      onChanged();
    } catch (problem) {
      setError(friendlyError(problem));
    }
  }

  return (
    <div className="space-y-2">
      <p>
        You said there is no {item.word} (evidence #{item.said.evidence_id}: “{item.said.text}”), but a photo
        suggests one (evidence #{item.seen.evidence_id}: “{item.seen.text}”). You can also take a new photo.
      </p>
      {!closed && (
        <>
          <input className="field" aria-label="Reason" placeholder="Why? (3+ letters)" value={reason}
            onChange={(event) => setReason(event.target.value)} />
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn" disabled={reason.trim().length < 3} onClick={() => keep("said")}>
              There is no {item.word}
            </button>
            <button type="button" className="btn" disabled={reason.trim().length < 3} onClick={() => keep("seen")}>
              The photo is right
            </button>
          </div>
        </>
      )}
      {error && <p className="text-danger">{error}</p>}
    </div>
  );
}
