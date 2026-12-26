"use client";

import { useState } from "react";
import { FieldsForm } from "@/components/FieldsForm";
import { StatusBadge} from "@/components/StatusBadge";
import { Timeline } from "@/components/Timeline";
import { EvidenceGallery } from "@/components/EvidenceGallery";
import {
  api,
  EVIDENCE_LABELS,
  friendlyError,
  STEP_STATE,
  type TaskSessionDetail,
} from "@/lib/api";
import { ChatPanel } from "@/components/ChatPanel";
import { useText } from "@/lib/text";
import { useSettings } from "@/lib/settings";
import { PhotoCapture } from "@/components/PhotoCapture";
/** The guided checklist: one step per screen. All rules are decided by the server. */
export function TaskRunner({
  data,
  title,
  onChanged,
}: {
  data: TaskSessionDetail;
  title: string;
  onChanged: () => void;
}) {
  const [viewedId, setViewedId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [skipping, setSkipping] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);

  const steps = data.steps;
  const { role, language } = useSettings();
  const t = useText();
  const say = (item?: { instruction: string; instruction_hi?: string | null }) =>
    (language === "hi" && item?.instruction_hi) || item?.instruction;
  const submitted = data.status === "submitted";
  const closed = submitted || role === "reviewer";

  // Show the step the server says is current, until the worker moves to another one.
  const shownId = viewedId ?? data.current_step_id ?? steps[0]?.step_id;
  const index = Math.max(0, steps.findIndex((step) => step.step_id === shownId));
  const step = steps[index];

  function afterChange() {
    onChanged();
    setRefresh((n) => n + 1);
  }

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setMessage("");
    try {
      await action();
      afterChange();
      return true;
    } catch (problem) {
      setMessage(friendlyError(problem));
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function moveTo(state: string, why?: string) {
    const ok = await run(() =>
      api.post(`/task-sessions/${data.id}/steps/${step.step_id}/move`, { state, reason: why ?? null }),
    );
    if (!ok) return;
    setSkipping(false);
    setReason("");
    // After finishing a step, move on to the next one.
    if (state === "captured" && steps[index + 1]) setViewedId(steps[index + 1].step_id);
  }

  function submitTask() {
    return run(() => api.post(`/task-sessions/${data.id}/submit`));
  }

  if (!step) return <p className="text-muted">This task has no steps.</p>;

  const state = STEP_STATE[step.state] ?? { symbol: "?", label: step.state };
  const percent = data.progress.total ? Math.round((data.progress.captured / data.progress.total) * 100) : 0;

  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold">{title}</h1>
            <p className="font-mono text-xs text-muted">TSK-{data.id}</p>
          </div>
          <button
            type="button"
            className="btn font-mono"
            aria-expanded={drawerOpen}
            aria-label={`Step ${index + 1} of ${steps.length}. Show all steps`}
            onClick={() => setDrawerOpen((open) => !open)}
          >
            ☰ {index + 1}/{steps.length}
          </button>
        </div>
        <div
          role="progressbar"
          aria-label="Task progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
          className="h-1.5 overflow-hidden rounded-full bg-border"
        >
          <div className="h-full bg-accent" style={{ width: `${percent}%` }} />
        </div>
        <StatusBadge status={data.status} />
      </div>

      {drawerOpen && (
        <ol className="space-y-2">
          {steps.map((item, i) => {
            const look = STEP_STATE[item.state] ?? { symbol: "?", label: item.state };
            return (
              <li key={item.step_id}>
                <button
                  type="button"
                  aria-current={i === index ? "step" : undefined}
                  className={`btn w-full justify-between ${i === index ? "btn-primary" : ""}`}
                  onClick={() => {
                    setViewedId(item.step_id);
                    setDrawerOpen(false);
                    setSkipping(false);
                    setMessage("");
                  }}
                >
                  <span className="text-left">
                    {i + 1}. {say(item) || item.step_id}
                    {!item.mandatory && " (optional)"}
                  </span>
                  <span className="shrink-0">
                    {look.symbol} {item.locked && item.state === "pending" ? "Locked" : look.label}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      )}
      <ChatPanel
        sessionId={data.id}
        closed={closed}
        instruction={say(data.steps.find((item) => item.step_id === data.current_step_id))}
        onNext={() => {
          const next = steps[index + 1];
          if (next) setViewedId(next.step_id);
        }}
        refresh={refresh}
        onReply={(reply) => {
            setViewedId(reply.session.current_step_id ?? reply.worker_message.step_id);
            setSkipping(false);
            setMessage("");
            afterChange();
        }}
        />
      {/* Current step */}
      <section className="card space-y-3" aria-labelledby="step-title">
        <span className="badge bg-info-soft text-accent">
          Step {index + 1} · {step.mandatory ? "Mandatory" : "Optional"}
        </span>
        <div className="flex items-start justify-between gap-3">
          <h2 id="step-title" className="text-xl font-semibold">
            {say(step) || step.step_id}
          </h2>
          <span className="badge border-border whitespace-nowrap">
            {state.symbol} {state.label}
          </span>
        </div>

        {step.required_evidence_types.length > 0 && (
          <div>
            <p className="text-sm font-medium">What is needed for this step</p>
            <ul className="mt-1 flex flex-wrap gap-2">
              {step.required_evidence_types.map((type) => (
                <li key={type} className="badge border-border bg-info-soft">
                  {EVIDENCE_LABELS[type] ?? type}
                </li>
              ))}
            </ul>
            <p className="mt-1 text-sm text-muted">
              Photo and voice capture arrive in a later phase. For now, type the details below.
            </p>
          </div>
        )}

        {step.reason && (
          <p className="text-sm">
            <span className="font-medium">Reason given:</span> {step.reason}
          </p>
        )}

        {step.locked && step.state === "pending" && (
          <p className="rounded-lg bg-warn-soft p-3 text-warn" role="status">
            Locked. Finish {step.locked_by.join(", ")} first.
          </p>
        )}

        {message && (
          <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
            {message}
          </p>
        )}

        {/* Actions for this step's current state */}
        {!closed && (
          <div className="space-y-2">
            {step.state === "pending" && !step.locked && (
              <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={() => moveTo("active")}>
                {t("Start this step")}
              </button>
            )}
            {step.state === "pending" && step.locked && (
              <button
                type="button"
                className="btn w-full"
                onClick={() => setViewedId(step.locked_by[0])}
              >
                Go to {step.locked_by[0]}
              </button>
            )}
            {step.state === "active" && (
              <>
                <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={() => moveTo("captured")}>
                  {t("Mark step done")}
                </button>
                <button type="button" className="btn w-full" disabled={busy} onClick={() => moveTo("needs_attention")}>
                  {t("Something is wrong")}
                </button>
              </>
            )}
            {(step.state === "captured" || step.state === "skipped_with_reason" || step.state === "needs_attention") && (
              <button type="button" className="btn w-full" disabled={busy} onClick={() => moveTo("active")}>
                {t(step.state === "needs_attention" ? "Try again" : "Reopen this step")}
              </button>
            )}

            {!step.mandatory &&
              (step.state === "active" || step.state === "needs_attention") &&
              (skipping ? (
                <div className="space-y-2">
                  <label htmlFor="skip-reason" className="block text-sm font-medium">
                    Why are you skipping this step?
                  </label>
                  <textarea
                    id="skip-reason"
                    className="field !min-h-24 py-2"
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                  />
                  <div className="flex gap-2">
                    <button type="button" className="btn flex-1" onClick={() => setSkipping(false)}>
                      Cancel
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary flex-1"
                      disabled={busy}
                      onClick={() => moveTo("skipped_with_reason", reason)}
                    >
                      Skip step
                    </button>
                  </div>
                </div>
              ) : (
                <button type="button" className="btn w-full" onClick={() => setSkipping(true)}>
                  {t("Skip this optional step")}
                </button>
              ))}
          </div>
        )}
        <PhotoCapture
          key={step.step_id}
          sessionId={data.id}
          step={step}
          closed={closed}
          onChanged={afterChange}
          refresh={refresh}
        />
        <EvidenceGallery
          sessionId={data.id}
          stepId={step.step_id}
          closed={closed}
          refresh={refresh}
          onChanged={afterChange}
        />
      </section>

      {/* Back and next */}
      <div className="flex gap-2">
        <button
          type="button"
          className="btn flex-1"
          disabled={index === 0}
          onClick={() => {
            setViewedId(steps[index - 1].step_id);
            setSkipping(false);
            setMessage("");
          }}
        >
          {t("← Back")}
        </button>
        <button
          type="button"
          className="btn flex-1"
          disabled={index === steps.length - 1}
          onClick={() => {
            setViewedId(steps[index + 1].step_id);
            setSkipping(false);
            setMessage("");
          }}
        >
          {t("Next →")}
        </button>
      </div>

      {/* Details the pack asks for */}
      <section aria-labelledby="details-title" className="space-y-3">
        <h2 id="details-title" className="text-lg font-semibold">
          {t("Details to record")}
        </h2>
        <FieldsForm sessionId={data.id}  closed={closed} onSaved={() => setRefresh((n) => n + 1)} refresh={refresh}/>
      </section>

      {/* Submit */}
      <section aria-labelledby="submit-title" className="card space-y-2">
        <h2 id="submit-title" className="font-semibold">
          Finish
        </h2>
        {submitted ? (
            <p className="text-ok">This task was submitted for review.</p>
            ) : closed ? (
            <p className="text-muted">Read-only in reviewer mode.</p>
            ) : data.status === "ready_for_review" ? (
          <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={submitTask}>
            {t("Submit for review")}
          </button>
        ) : (
          <p className="text-muted">
            {data.progress.mandatory_pending} required{" "}
            {data.progress.mandatory_pending === 1 ? "step is" : "steps are"} still open
            {data.status === "blocked" ? ", and a step needs attention" : ""}. You can submit when they are done.
          </p>
        )}
      </section>

      {/* Timeline */}
      <section aria-labelledby="timeline-title" className="space-y-2">
        <h2 id="timeline-title" className="text-lg font-semibold">
          Recent activity
        </h2>
        <Timeline sessionId={data.id} refresh={refresh} />
      </section>
    </div>
  );
}