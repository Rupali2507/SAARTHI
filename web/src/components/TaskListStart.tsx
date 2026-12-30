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
const TASKLIST_PROMPT = "Upload your own task list, or type or paste it, to start working. I'll turn it into an ordered checklist and guide you through each step.";
const PASTE_EXAMPLE = "1. Check the lockout\n2. Take a photo of the pressure gauge\n3. Record the reading";
const PASTE_LIMIT = 100000; // characters; the server allows more, but nobody types this much

type Mode = "upload" | "paste";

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
  const [mode, setMode] = useState<Mode>("upload");
  const [pasted, setPasted] = useState("");
  const [listName, setListName] = useState("");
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

  async function sendTyped() {
    const text = pasted.trim();
    if (busy) return;
    if (!text) {
      setError("Type or paste your task list first. Put each step on its own line.");
      return;
    }
    setBusy(true);
    setError("");
    const form = new FormData();
    form.append("text", text);
    if (listName.trim()) form.append("title", listName.trim());
    try {
      const session = await api.upload<TaskSessionDetail>(`/task-sessions/${sessionId}/tasklist`, form);
      onUploaded(session);
    } catch (problem) {
      setError(friendlyError(problem)); // the typed text stays, so nothing is lost
    } finally {
      setBusy(false);
    }
  }

  function choose(next: Mode) {
    setMode(next);
    setError("");
  }

  // Left and right arrows move between the two options, as in any tab list.
  function onTabKey(event: React.KeyboardEvent) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    choose(mode === "upload" ? "paste" : "upload");
    document.getElementById(mode === "upload" ? "tasklist-tab-paste" : "tasklist-tab-upload")?.focus();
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
        <p className="task-landing-note">Upload your own task list, or type or paste it, to start working.</p>

        <div className="task-landing-tabs" role="tablist" aria-label="How to add your task list" onKeyDown={onTabKey}>
          <button
            type="button"
            role="tab"
            id="tasklist-tab-upload"
            aria-selected={mode === "upload"}
            aria-controls="tasklist-panel-upload"
            tabIndex={mode === "upload" ? 0 : -1}
            disabled={busy}
            onClick={() => choose("upload")}
          >
            Upload a file
          </button>
          <button
            type="button"
            role="tab"
            id="tasklist-tab-paste"
            aria-selected={mode === "paste"}
            aria-controls="tasklist-panel-paste"
            tabIndex={mode === "paste" ? 0 : -1}
            disabled={busy}
            onClick={() => choose("paste")}
          >
            Type or paste
          </button>
        </div>

        {mode === "paste" && (
          <div
            className={`task-paste-box ${busy ? "is-uploading" : ""}`}
            role="tabpanel"
            id="tasklist-panel-paste"
            aria-labelledby="tasklist-tab-paste"
          >
            <label className="sr-only" htmlFor="tasklist-name">
              Name of your task list (optional)
            </label>
            <input
              id="tasklist-name"
              className="task-paste-name"
              placeholder="Name of your task list (optional)"
              maxLength={120}
              value={listName}
              disabled={busy}
              onChange={(event) => setListName(event.target.value)}
            />
            <label className="sr-only" htmlFor="tasklist-text">
              Your task list, one step per line
            </label>
            <textarea
              id="tasklist-text"
              className="task-paste-text"
              rows={8}
              maxLength={PASTE_LIMIT}
              placeholder={PASTE_EXAMPLE}
              value={pasted}
              disabled={busy}
              onChange={(event) => {
                setPasted(event.target.value);
                setError("");
              }}
              onKeyDown={(event) => {
                if ((event.ctrlKey || event.metaKey) && event.key === "Enter") void sendTyped();
              }}
            />
            <div className="task-paste-footer">
              <p>One step per line. Numbers or bullets are fine. Mention a photo in a step to ask for one.</p>
              <button type="button" className="task-paste-send" disabled={busy || !pasted.trim()} onClick={() => void sendTyped()}>
                <span>{busy ? "Reading your task list…" : "Create my checklist"}</span>
                <span className="task-upload-arrow" aria-hidden="true">↑</span>
              </button>
            </div>
          </div>
        )}

        <div
          hidden={mode !== "upload"}
          role="tabpanel"
          id="tasklist-panel-upload"
          aria-labelledby="tasklist-tab-upload"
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

        {mode === "upload" && <p className="task-upload-formats">PDF, Word, text, CSV, JPG, or PNG · up to 15 MB</p>}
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