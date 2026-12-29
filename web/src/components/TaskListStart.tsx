"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { api, friendlyError } from "@/lib/api";
import type { TaskSessionDetail } from "@/lib/api";
import { updateSettings, useSettings } from "@/lib/settings";
import { SaarthiOrb } from "@/components/SaarthiOrb";
import { ThemeSwitcher } from "@/components/ThemeSwitcher";

const TASKLIST_ACCEPT = ".pdf,.docx,.txt,.md,.csv,.png,.jpg,.jpeg,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,text/markdown,text/csv,image/png,image/jpeg";
const TASKLIST_PROMPT = "Please upload your own task list to start working. I'll turn it into an ordered checklist and guide you through each step.";

export function TaskListStart({
  sessionId,
  workerName,
  existingTaskHref,
  onUploaded,
}: {
  sessionId: number;
  workerName?: string;
  existingTaskHref?: string;
  onUploaded: (session: TaskSessionDetail) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const spoke = useRef(false);
  const [busy, setBusy] = useState(false);
  const [fileName, setFileName] = useState("");
  const [error, setError] = useState("");
  const { readAloud } = useSettings();

  useEffect(() => {
    if (!readAloud || spoke.current || !window.speechSynthesis) return;
    const utterance = new SpeechSynthesisUtterance(TASKLIST_PROMPT);
    utterance.lang = "en-IN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
    spoke.current = true;
  }, [readAloud]);

  async function upload(file?: File) {
    if (!file || busy) return;
    setBusy(true);
    setFileName(file.name);
    setError("");
    const form = new FormData();
    form.append("file", file);
    try {
      const session = await api.upload<TaskSessionDetail>(`/task-sessions/${sessionId}/tasklist`, form);
      onUploaded(session);
    } catch (problem) {
      setError(friendlyError(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="task-theme task-landing-theme">
      <header className="task-landing-header">
        <LinkHome />
        <div className="task-landing-header-actions">
          <ThemeSwitcher />
          <button
            type="button"
            className="task-landing-voice"
            aria-pressed={readAloud}
            onClick={() => {
              const next = !readAloud;
              if (!next) window.speechSynthesis?.cancel();
              updateSettings({ readAloud: next });
            }}
          >
            <span className={`task-status-dot ${readAloud ? "is-on" : ""}`} aria-hidden="true" />
            Voice {readAloud ? "On" : "Off"}
          </button>
        </div>
      </header>

      <section className="task-landing-content" aria-labelledby="tasklist-welcome">
        <SaarthiOrb />
        <p className="task-landing-eyebrow">YOUR FIELDWORK, ONE STEP AT A TIME</p>
        <h1 id="tasklist-welcome">Hello{workerName ? `, ${workerName}` : ""}.</h1>
        <p className="task-landing-note">Please upload your own task list to start working.</p>

        <div
          className={`task-upload-box ${busy ? "is-uploading" : ""}`}
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            void upload(event.dataTransfer.files[0]);
          }}
        >
          <button type="button" className="task-upload-open" disabled={busy} onClick={() => input.current?.click()}>
            <span className="task-upload-plus" aria-hidden="true">+</span>
            <span>{busy ? "Reading your task list…" : "Choose your task list"}</span>
            <span className="task-upload-arrow" aria-hidden="true">↑</span>
          </button>
          <p>{fileName && busy ? fileName : "Drop a file here or browse to upload"}</p>
          <input
            ref={input}
            className="sr-only"
            type="file"
            accept={TASKLIST_ACCEPT}
            disabled={busy}
            aria-label="Upload your task list"
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              void upload(file);
            }}
          />
        </div>

        <p className="task-upload-formats">PDF, Word, text, CSV, JPG, or PNG · up to 15 MB</p>
        {existingTaskHref && (
          <Link className="task-existing-link" href={existingTaskHref}>
            View your completed task
          </Link>
        )}
        {error && <p role="alert" className="task-landing-error">{error}</p>}
      </section>
    </main>
  );
}

function LinkHome() {
  return (
    <Link href="/workspace" className="task-landing-brand" aria-label="SAARTHI tasks home">
      <BrandMark className="task-landing-brand-mark" />
      <span className="task-landing-wordmark">SAARTHI</span>
    </Link>
  );
}
