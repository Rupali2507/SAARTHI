"use client";

import { useState } from "react";
import { SourceChip } from "@/components/SourceChip";
import { api, friendlyError, type FieldRead } from "@/lib/api";
import { BOARD_LOOK, boardStatus, type Candidate, type EvidenceRow, type Gap } from "@/lib/phase5";
import { useSettings } from "@/lib/settings";
import { useLoad } from "@/lib/use-load";


/** Status board and confirmation: every field, what backs it, and what still needs a yes. */
export function ValuesPanel({
  sessionId,
  closed,
  refresh,
  onChanged,
  onGoToStep,
}: {
  sessionId: number;
  closed: boolean;
  refresh: number;
  onChanged: () => void;
  onGoToStep: (stepId: string) => void;
}) {
  const { language } = useSettings();
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const base = `/task-sessions/${sessionId}`;
  const stamp = `r=${refresh}.${version}`;
  const fields = useLoad<FieldRead[]>(`${base}/fields?${stamp}`);
  const candidates = useLoad<Candidate[]>(`${base}/candidates?${stamp}`);
  const evidence = useLoad<EvidenceRow[]>(`${base}/evidence?${stamp}`);
  const gaps = useLoad<Gap[]>(`${base}/gaps?lang=${language === "hi" ? "hi" : "en"}&${stamp}`);

  const rows = new Map((evidence.data ?? []).map((e) => [e.id, e]));
  const found = candidates.data ?? [];
  const problem = fields.error || candidates.error || evidence.error || gaps.error;

  function changed() {
    setVersion((n) => n + 1);
    onChanged();
  }

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setNotice("");
    try {
      await action();
      changed();
    } catch (failure) {
      setNotice(friendlyError(failure));
    }
    setBusy(false);
  }

  /** Read any recording or picture that has no text yet, then look for values. */
  const findValues = () =>
    run(async () => {
      let unread = 0;
      const all = await api.get<EvidenceRow[]>(`${base}/evidence`);
      const replaced = new Set(all.map((e) => e.supersedes_id));
      for (const item of all) {
        if (item.capture_method === "pack" || replaced.has(item.id)) continue;
        try {
          if (item.type === "audio" && !item.transcript) {
            await api.post(`${base}/transcribe`, { evidence_id: item.id });
          } else if ((item.type === "photo" || item.type === "document") && !item.ocr) {
            await api.post(`${base}/evidence/${item.id}/ocr`, {});
          }
        } catch {
          unread += 1; // the other files are still worth reading
        }
      }
      const list = await api.post<Candidate[]>(`${base}/extract`, {});
      const waiting = list.filter((c) => c.status === "pending").length;
      setNotice(
        `${waiting} value${waiting === 1 ? "" : "s"} to check.` +
          (unread ? ` ${unread} file(s) could not be read.` : ""),
      );
    });

  const decide = (id: number, action: "accept" | "edit" | "reject", value?: string, reason?: string) =>
    run(() =>
      api.post(`${base}/candidates/${id}/decision`, { action, value: value ?? null, reason: reason || null }),
    );

  return (
    <section aria-labelledby="values-title" className="space-y-3">
      <h2 id="values-title" className="text-lg font-semibold">
        Field status
      </h2>
      {!closed && (
        <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={findValues}>
          {busy ? "Working…" : "Find values in my evidence"}
        </button>
      )}
      {(notice || problem) && (
        <p role="status" className="rounded-lg bg-info-soft p-3">
          {notice || problem}
        </p>
      )}
      {!fields.data && !fields.error && <p className="text-muted">Loading…</p>}

      {fields.data?.map((field) => {
        const mine = found.filter((c) => c.field_id === field.field_id);
        const look = BOARD_LOOK[boardStatus(field, mine)];
        const gap = gaps.data?.find((g) => g.field_id === field.field_id);
        const unit = field.unit ? ` ${field.unit}` : "";
        return (
          <article key={field.field_id} className="card space-y-2">
            <div className="flex items-start justify-between gap-2">
              <h3 className="font-medium">
                {field.label}
                {field.required && <span className="text-danger"> *</span>}
              </h3>
              <span className={`badge whitespace-nowrap ${look.tone}`}>
                {look.symbol} {look.label}
              </span>
            </div>

            {field.value !== null && (
              <>
                <p className="text-xl font-semibold">
                  {field.value}
                  {unit}
                </p>
                <div className="flex flex-wrap gap-2">
                  {field.evidence_ids.map((id) => {
                    const match = mine.find((c) => c.evidence_id === id && c.value === field.value);
                    return (
                      <SourceChip
                        key={id}
                        evidenceId={id}
                        evidence={rows.get(id)}
                        where={match?.locator}
                        quote={match?.quote}
                      />
                    );
                  })}
                </div>
              </>
            )}
            {field.status === "not_observed" && <p className="text-sm">Reason: {field.reason}</p>}

            {mine
              .filter((c) => c.status === "pending")
              .map((c) => (
                <Proposal
                  key={c.id}
                  candidate={c}
                  evidence={rows.get(c.evidence_id)}
                  replaces={field.value !== null && field.value !== c.value ? `${field.value}${unit}` : null}
                  disabled={busy || closed}
                  onDecide={(action, value, reason) => decide(c.id, action, value, reason)}
                />
              ))}

            {gap && gap.candidate_ids.length === 0 && (
              <div className="space-y-2 rounded-lg bg-warn-soft p-3">
                <p>{gap.question}</p>
                {gap.step_id && !closed && (
                  <button type="button" className="btn text-sm" onClick={() => onGoToStep(gap.step_id!)}>
                    Go to that step
                  </button>
                )}
              </div>
            )}
          </article>
        );
      })}
    </section>
  );
}

/** One found value: nothing is saved until the worker accepts or corrects it. */
function Proposal({
  candidate,
  evidence,
  replaces,
  disabled,
  onDecide,
}: {
  candidate: Candidate;
  evidence?: EvidenceRow;
  replaces: string | null;
  disabled: boolean;
  onDecide: (action: "accept" | "edit" | "reject", value?: string, reason?: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(candidate.value);
  const [reason, setReason] = useState("");
  const blocked = disabled || (replaces !== null && reason.trim().length < 3);
  const unit = candidate.unit ? ` ${candidate.unit}` : "";

  return (
    <div className="space-y-2 rounded-lg border border-border p-3">
      <p>
        Found: <strong>{candidate.value + unit}</strong>
        {replaces && <span className="text-warn"> (would replace {replaces})</span>}
      </p>
      <SourceChip
        evidenceId={candidate.evidence_id}
        evidence={evidence}
        where={candidate.locator}
        quote={candidate.quote}
      />
      {replaces && !disabled && (
        <input
          className="field"
          aria-label="Reason for your choice"
          placeholder="Why? (needed when values differ)"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
      )}
      {editing ? (
        <div className="flex gap-2">
          <input
            className="field"
            aria-label="Correct value"
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
          />
          <button
            type="button"
            className="btn btn-primary"
            disabled={blocked || !draft.trim()}
            onClick={() => onDecide("edit", draft.trim(), reason.trim())}
          >
            Save
          </button>
          <button type="button" className="btn" onClick={() => setEditing(false)}>
            Cancel
          </button>
        </div>
      ) : (
        <div className="flex gap-2">
          <button type="button" className="btn btn-primary flex-1" disabled={disabled} onClick={() => onDecide("accept")}>
            Accept
          </button>
          <button type="button" className="btn flex-1" disabled={blocked} onClick={() => onDecide("accept", undefined, reason.trim())}>
            Edit
          </button>
          <button type="button" className="btn flex-1" disabled={blocked} onClick={() => onDecide("reject", undefined, reason.trim())}>
            Reject
          </button>
        </div>
      )}
    </div>
  );
}