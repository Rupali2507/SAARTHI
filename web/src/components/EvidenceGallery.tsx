"use client";

import { useState } from "react";
import { EvidenceViewer, type Item } from "@/components/EvidenceViewer";
import { API_URL, friendlyError } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

/** All audio, photos and documents of a task, plus document upload. */
export function EvidenceGallery({
  sessionId,
  stepId,
  closed,
  refresh,
  onChanged,
  items,
  readOnly = false,
  allSteps = false,
}: {
  sessionId: number;
  stepId: string;
  closed: boolean;
  refresh: number;
  onChanged: () => void;
  items?: Item[];
  readOnly?: boolean;
  allSteps?: boolean;
}) {
  const [version, setVersion] = useState(0);
  const [openId, setOpenId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const list = useLoad<Item[]>(items ? null : `/task-sessions/${sessionId}/evidence?r=${refresh}.${version}`);

  const all = (items ?? list.data ?? []).filter((item) => allSteps || item.step_id === stepId);
  const replaced = new Set(all.map((i) => i.supersedes_id));
  const files = all.filter((i) => ["photo", "document", "audio", "note"].includes(i.type) && !replaced.has(i.id));
  const open = files.find((i) => i.id === openId);

  function changed() {
    setVersion((n) => n + 1);
    onChanged();
  }

  async function upload(file: File) {
    setBusy(true);
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("step_id", stepId);
      form.append("kind", "document");
      const response = await fetch(`${API_URL}/task-sessions/${sessionId}/evidence/upload`, {
        method: "POST",
        credentials: "include",
        body: form,
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail?.message ?? "Upload failed. Please try again.");
      setNotice(body.quality?.passed === false ? body.quality.message : "Document saved.");
      changed();
    } catch (problem) {
      setNotice(friendlyError(problem));
    }
    setBusy(false);
  }

  return (
    <section className="card space-y-3" aria-label="Step evidence">
      <h3 className="font-semibold">
        Evidence ({files.length})
      </h3>
      {!closed && !readOnly && (
        <label className="btn relative w-full cursor-pointer focus-within:outline">
          {busy ? "Checking…" : "Upload document (PDF, JPG, PNG)"}
          <input
            type="file"
            accept="application/pdf,image/jpeg,image/png"
            className="sr-only"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) upload(file);
            }}
          />
        </label>
      )}
      {(notice || list.error) && (
        <p role="status" className="rounded-lg bg-info-soft p-3">
          {notice || list.error}
        </p>
      )}

      {open && (
        <EvidenceViewer
          key={open.id}
          sessionId={sessionId}
          item={open}
          closed={closed || readOnly}
          onChanged={changed}
          onClose={() => setOpenId(null)}
        />
      )}

      <ul className="space-y-2">
        {files.map((item) => (
          <li key={item.id} className="space-y-1 rounded-lg border border-border p-2 text-sm">
            <p className="flex justify-between gap-2">
              <span className="font-medium capitalize">
                {item.type} #{item.id} · {item.step_id ?? "whole task"}
              </span>
              <span className="text-xs text-muted">
                {new Date(/[zZ]|[+-]\d\d:\d\d$/.test(item.created_at) ? item.created_at : `${item.created_at}Z`).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}
              </span>
            </p>
            {item.capture_method === "pack" && <p className="text-muted">Reference from task pack</p>}
            {item.quality && (
              <p className={item.quality.passed ? "text-ok" : "text-danger"}>
                {item.quality.passed ? "✓ Accepted" : `! ${item.quality.message}`}
              </p>
            )}
            {item.type === "note" ? (
              <p className="whitespace-pre-wrap">{item.content ?? "Note recorded"}</p>
            ) : item.type === "audio" ? (
              <audio controls preload="none" src={`${API_URL}/evidence/${item.id}/file`} className="w-full" />
            ) : (
              <button type="button" className="btn text-sm" onClick={() => setOpenId(item.id)}>
                Open
              </button>
            )}
          </li>
        ))}
      </ul>
      {files.length === 0 && <p className="text-sm text-muted">No evidence recorded yet.</p>}
    </section>
  );
}
