"use client";

import { useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";
import type { Item } from "@/components/EvidenceViewer";
import {
  api,
  friendlyError,
  type TaskSessionDetail,
  type FieldRead,
} from "@/lib/api";
import { ChatPanel } from "@/components/ChatPanel";
import { useLoad } from "@/lib/use-load";
import { useText } from "@/lib/text";
import { updateSettings, useSettings } from "@/lib/settings";
import { PhotoCapture } from "@/components/PhotoCapture";
import { ResultsPanel } from "@/components/ResultsPanel";
import { ContradictionPrompt } from "@/components/ContradictionPrompt";
import { ValuesPanel } from "@/components/ValuesPanel";

function checklistLabel(instruction: string) {
  return instruction
    .replace(/^\s*\[[ xX]\]\s*/, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/#{1,6}\s*/g, " ")
    .replace(/_{3,}/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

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
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [submittedNow, setSubmittedNow] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const audit = useLoad<{ valid: boolean; entries: number }>(`/task-sessions/${data.id}/audit/verify?r=${refresh}`);
  const evidence = useLoad<Item[]>(`/task-sessions/${data.id}/evidence?r=${refresh}`);
  const fields = useLoad<FieldRead[]>(`/task-sessions/${data.id}/fields?r=${refresh}`);

  const steps = data.steps;
  const { language } = useSettings();
  const t = useText();
  const say = (item?: { instruction: string; instruction_hi?: string | null }) =>
    (language === "hi" && item?.instruction_hi) || item?.instruction;
  const submitted = data.status === "submitted";
  const closed = submitted || isReviewer;

  // Show the step the server says is current, until the worker moves to another one.
  const shownId = data.current_step_id ?? steps[steps.length - 1]?.step_id;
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

  async function submitTask() {
    const ok = await run(() => api.post(`/task-sessions/${data.id}/submit`));
    if (ok) setSubmittedNow(true);
  }

  if (submittedNow) {
    return (
      <section className="task-submit-confirmation" role="status">
        <div className="task-submit-card">
          <span className="task-submit-check" aria-hidden="true">✓</span>
          <h1>Task submitted successfully</h1>
          <p>Your task has been completed and submitted for review.</p>
          <a href="/workspace" className="btn btn-primary">Back to workspace</a>
        </div>
      </section>
    );
  }

  if (!step) return <p className="text-muted">This task has no steps.</p>;

  const percent = data.progress.total ? Math.round((data.progress.captured / data.progress.total) * 100) : 0;
  const completedCount = steps.filter(
    (item) => item.state === "captured" || item.state === "skipped_with_reason",
  ).length;
  const checklistPercent = steps.length ? Math.round((completedCount / steps.length) * 100) : 0;
  const canUpload = data.status !== "ready_for_review" &&
    step.state !== "captured" && step.state !== "skipped_with_reason" &&
    (step.required_evidence_types.includes("photo") || (step.photos?.length ?? 0) > 0);


  const checklist = (
    <ol className="task-checklist-list">
      {steps.map((item, i) => {
        const labels: Record<string, { symbol: string; label: string }> = { pending: { symbol: "○", label: "To do" }, active: { symbol: "▶", label: "In progress" }, captured: { symbol: "✓", label: "Completed" }, skipped_with_reason: { symbol: "–", label: "Skipped" } };
        const look = labels[item.state] ?? { symbol: "!", label: item.state.replace(/_/g, " ") };
        const unavailable = item.locked && item.state === "pending";
        const label = checklistLabel(say(item) || item.step_id);
        const completed = item.state === "captured" || item.state === "skipped_with_reason";
        return (
          <li key={item.step_id}>
            <div
              aria-current={i === index ? "step" : undefined}
              className={`task-checklist-step${i === index ? " is-current" : ""}${completed ? " is-complete" : ""}${item.state === "pending" ? " is-pending" : ""}${unavailable ? " is-locked" : ""}`}
            >
              <span className="task-checklist-step-number" aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
              <span className="task-checklist-step-copy">
                <span className="task-checklist-step-label" title={label}>{label}</span>
                <span className="task-checklist-step-status">
                  {item.state === "captured" ? "Completed" : item.state === "skipped_with_reason" ? "Skipped with reason" : look.label}{item.mandatory ? "" : " · Optional"}
                </span>
              </span>
              <span className="task-checklist-step-icon" aria-hidden="true">{item.state === "skipped_with_reason" ? "–" : completed ? "✓" : look.symbol}</span>
            </div>
          </li>
        );
      })}
    </ol>
  );

  const finish = submitted ? (
    <p role="status" className="text-ok">✓ This task was submitted for review.</p>
  ) : data.status === "ready_for_review" && !closed ? (
    <div className="task-finish space-y-2 rounded-xl border border-border p-3">
      <p role="status" className="text-ok">✓ All required steps are done.</p>
      <button type="button" className="btn btn-primary" disabled={busy} onClick={submitTask}>
        {t("Submit for review")}
      </button>
      {message && <p role="alert" className="text-danger">{message}</p>}
    </div>
  ) : null;

  return (
    <div className="task-app">
      <aside className="task-sidebar hidden md:flex">
        <div className="task-sidebar-main">
          <div className="task-sidebar-heading">
            <div>
              <p className="task-sidebar-eyebrow">FIELD WORK PLAN</p>
              <h2>Checklist</h2>
            </div>
            <span className="task-sidebar-count">{completedCount}<span> / {steps.length}</span></span>
          </div>
          <div
            className="task-sidebar-progress"
            role="progressbar"
            aria-label="Checklist progress"
            aria-valuemin={0}
            aria-valuemax={steps.length}
            aria-valuenow={completedCount}
          >
            <span style={{ width: `${checklistPercent}%` }} />
          </div>
          <p className="task-sidebar-hint">Step {index + 1} of {steps.length} · {checklistPercent}% complete</p>
          {checklist}
        </div>
        {audit.data && (
          <div className="task-audit rounded-xl border border-border p-3 text-sm text-muted">
            <span className={`task-audit-indicator${audit.data.valid ? " is-valid" : ""}`} aria-hidden="true">
              {audit.data.valid ? "✓" : "!"}
            </span>
            <div>
              <p className="font-mono text-xs">ACTIVITY LOG</p>
              <span>{audit.data.entries} {audit.data.entries === 1 ? "entry" : "entries"} · {audit.data.valid ? "Verified" : "Needs review"}</span>
            </div>
          </div>
        )}
      </aside>

      <div className="task-main">
        <header className="task-topbar">
          <a href="/workspace" className="task-back btn" aria-label="Back to tasks">← <span>Tasks</span></a>
          <BrandMark className="task-mark" width={38} height={29} />
          <h1 className="task-heading min-w-0 flex-1 truncate">
            <b>SAARTHI</b> <span className="text-muted">/ {title}</span>
          </h1>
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
          <ThemeSwitcher />
        </header>

        <div className="task-content">
          <div className="task-content-inner">
        <div className="task-progress space-y-2 md:hidden">
          <button type="button" className="flex w-full justify-between gap-2 text-left text-sm" aria-expanded={drawerOpen} onClick={() => setDrawerOpen((open) => !open)}>
            <span>Step {index + 1} of {steps.length}<span className="md:hidden"> ▾</span></span>
            <span className="font-mono text-muted">{percent}% Complete</span>
          </button>
          <div role="progressbar" aria-label="Task progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} className="h-1.5 overflow-hidden rounded-full bg-border">
            <div className="h-full bg-accent" style={{ width: `${percent}%` }} />
          </div>
          {drawerOpen && <div className="md:hidden">{checklist}</div>}
        </div>
        <ChatPanel
          sessionId={data.id}
          currentStepId={step.step_id}
          steps={steps}
          evidence={evidence.data ?? []}
          fields={fields.data ?? []}
          onRecordsChanged={afterChange}
          closed={closed}
          instruction={data.status === "ready_for_review" || submitted ? undefined : say(step)}
          refresh={refresh}
          onReply={(reply) => {
            setMessage("");
            afterChange();
          }}
          finish={
            <>
              <ContradictionPrompt sessionId={data.id} refresh={refresh} closed={closed} onChanged={afterChange} />
              {finish}
            </>
          }
          capture={!closed && canUpload ? (
            <PhotoCapture key={step.step_id} sessionId={data.id} step={step}
              closed={closed} onChanged={afterChange} refresh={refresh} />
          ) : undefined}
        />
                <details className="task-evidence-drawer">
          <summary>Values and checks</summary>
          <div className="task-evidence-drawer-content space-y-6">
            <ValuesPanel sessionId={data.id} closed={closed} refresh={refresh} onChanged={afterChange} onGoToStep={(stepId) => {
    // Handle navigation to the requested step
  }} />
            <ResultsPanel sessionId={data.id} refresh={refresh} isReviewer={isReviewer}/>
          </div>
        </details>
          </div>
        </div>
      </div>
    </div>
  );
}
