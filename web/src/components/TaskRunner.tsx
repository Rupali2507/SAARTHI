"use client";

import { useRef, useState } from "react";
import { FieldsForm } from "@/components/FieldsForm";
import { BrandMark } from "@/components/BrandMark";
import Link from "next/link";
import { Timeline } from "@/components/Timeline";
import { EvidenceGallery } from "@/components/EvidenceGallery";
import {
  api,
  friendlyError,
  STEP_STATE,
  type TaskSessionDetail,
} from "@/lib/api";
import { ChatPanel } from "@/components/ChatPanel";
import { useLoad } from "@/lib/use-load";
import { useText } from "@/lib/text";
import { updateSettings, useSettings } from "@/lib/settings";
import { PhotoCapture } from "@/components/PhotoCapture";
import { ValuesPanel } from "@/components/ValuesPanel";
/** The guided checklist: one step per screen. All rules are decided by the server. */
export function TaskRunner({
  data,
  title,
  onChanged,
  isReviewer = false,
}: {
  data: TaskSessionDetail;
  title: string;
  onChanged: () => void;
  isReviewer?: boolean;
}) {
  const [viewedId, setViewedId] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [skipping, setSkipping] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);
  const photosRef = useRef<HTMLDivElement>(null);
  const audit = useLoad<{ valid: boolean; entries: number }>(`/task-sessions/${data.id}/audit/verify?r=${refresh}`);

  const steps = data.steps;
  const { language, readAloud } = useSettings();
  const t = useText();
  const say = (item?: { instruction: string; instruction_hi?: string | null }) =>
    (language === "hi" && item?.instruction_hi) || item?.instruction;
  const submitted = data.status === "submitted";
  const closed = submitted || isReviewer;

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
  const canUpload = step.required_evidence_types.includes("photo") || (step.photos?.length ?? 0) > 0;

  function show(id: string) {
    setViewedId(id);
    setDrawerOpen(false);
    setSkipping(false);
    setMessage("");
  }

  const checklist = (
    <ol className="space-y-1">
      {steps.map((item, i) => {
        const look = STEP_STATE[item.state] ?? { symbol: "?", label: item.state };
        const unavailable = item.locked && item.state === "pending";
        return (
          <li key={item.step_id}>
            <button
              type="button"
              aria-current={i === index ? "step" : undefined}
              aria-disabled={unavailable || undefined}
              disabled={unavailable}
              className={`flex min-h-11 w-full items-center gap-2 rounded-lg border px-2 text-left text-sm ${i === index ? "border-accent bg-info-soft" : "border-transparent text-muted"}`}
              onClick={() => {
                if (!unavailable) show(item.step_id);
              }}
            >
              <span aria-hidden>{look.symbol}</span>
              <span className="sr-only">{look.label}</span>
              {i + 1}. {say(item) || item.step_id}
              {!item.mandatory && " (optional)"}
            </button>
          </li>
        );
      })}
    </ol>
  );

  const card = (
    <div className="space-y-2 rounded-2xl border border-border p-3">
      <p className="flex justify-between gap-2 font-mono text-xs text-muted">
        <span>STEP {index + 1} · {step.mandatory ? "REQUIRED" : "OPTIONAL"}</span>
        <span>{state.symbol} {state.label}</span>
      </p>
      <p className="font-semibold">{say(step) || step.step_id}</p>
        {step.reason && (
          <p className="text-sm">
            <span className="font-medium">Reason given:</span> {step.reason}
          </p>
        )}

        {canUpload && (
          <div ref={photosRef} className="task-card-photo scroll-mt-4">
            <PhotoCapture
              key={step.step_id}
              sessionId={data.id}
              step={step}
              closed={closed}
              onChanged={afterChange}
              refresh={refresh}
            />
          </div>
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
    </div>
  );

  return (
    <div className="task-app">
      <aside className="task-sidebar hidden md:flex">
        <div className="space-y-2">
          <p className="font-mono text-xs text-muted">CHECKLIST · {index + 1} / {steps.length}</p>
          {checklist}
        </div>
        {audit.data && (
          <div className="task-audit rounded-xl border border-border p-3 text-sm text-muted">
            <p className="font-mono text-xs">AUDIT CHAIN</p>
            <span>{audit.data.entries} entries · {audit.data.valid ? "hash chain verified" : "chain broken"}</span>
          </div>
        )}
      </aside>

      <div className="task-main">
        <header className="task-topbar">
          <Link href="/workspace" className="task-back btn" aria-label="Back to tasks">← <span>Tasks</span></Link>
          <BrandMark className="task-mark" width={38} height={29} />
          <h1 className="task-heading min-w-0 flex-1 truncate">
            <b>SAARTHI</b> <span className="text-muted">/ {title}</span>
          </h1>
          <button
            type="button"
            className="task-voice-toggle"
            aria-pressed={readAloud}
            onClick={() => {
              window.speechSynthesis?.cancel();
              updateSettings({ readAloud: !readAloud });
            }}
          >
            <span className={`task-status-dot ${readAloud ? "is-on" : ""}`} aria-hidden="true" />
            Voice {readAloud ? "On" : "Off"}
          </button>
          <select
            aria-label="Language"
            className="task-language btn bg-surface"
            value={language}
            onChange={(event) => updateSettings({ language: event.target.value as "auto" | "en" | "hi" })}
          >
            <option value="auto">EN/HI</option>
            <option value="en">EN</option>
            <option value="hi">HI</option>
          </select>
        </header>

        <div className="task-content">
          <div className="task-content-inner">
        <div className="task-progress space-y-2">
          <button type="button" className="flex w-full justify-between gap-2 text-left text-sm" aria-expanded={drawerOpen} onClick={() => setDrawerOpen((open) => !open)}>
            <span>Step {index + 1} of {steps.length}<span className="md:hidden"> ▾</span></span>
            <span className="font-mono text-muted">{percent}% Complete</span>
          </button>
          <div role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} className="h-1.5 overflow-hidden rounded-full bg-border">
            <div className="h-full bg-accent" style={{ width: `${percent}%` }} />
          </div>
          {drawerOpen && <div className="md:hidden">{checklist}</div>}
        </div>
                {(data.status === "ready_for_review" || submitted) && (
          <section aria-label="Finish" className="task-finish mb-3 space-y-2 rounded-2xl border border-accent p-3">
            {submitted ? (
              <p role="status">✓ This task was submitted for review.</p>
            ) : (
              <>
                <p role="status">All steps are done.</p>
                {closed ? (
                  <p className="text-muted">Read-only in reviewer mode.</p>
                ) : (
                  <button type="button" className="btn btn-primary w-full" disabled={busy} onClick={submitTask}>
                    {t("Submit for review")}
                  </button>
                )}
              </>
            )}
            {message && (
              <p role="alert" className="text-danger">
                {message}
              </p>
            )}
          </section>
        )}

        <ChatPanel
          sessionId={data.id}
          currentStepId={step.step_id}
          closed={closed}
          instruction={say(step)}
          onNext={() => {
            if (steps[index + 1]) show(steps[index + 1].step_id);
          }}
          refresh={refresh}
          onReply={(reply) => {
            setViewedId(reply.session.current_step_id ?? reply.worker_message.step_id);
            setSkipping(false);
            setMessage("");
            afterChange();
          }}
          card={card}
          canUpload={canUpload}
          onUpload={() => photosRef.current?.scrollIntoView({ behavior: "smooth" })}
          onFlag={step.state === "active" ? () => moveTo("needs_attention") : undefined}
        />

        <details className="border-t border-border py-3">
          <summary className="tap">Evidence, details and finish</summary>
          <div className="space-y-4 pt-3">
        <EvidenceGallery
          sessionId={data.id}
          stepId={step.step_id}
          closed={closed}
          refresh={refresh}
          onChanged={afterChange}
        />
        <ValuesPanel
        sessionId={data.id}
        closed={closed}
        refresh={refresh}
        onChanged={afterChange}
        onGoToStep={(stepId) => {
          setViewedId(stepId);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
      />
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
        </details>
          </div>
        </div>
      </div>
    </div>
  );
}
