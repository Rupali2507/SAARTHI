"use client";

import { useState } from "react";
import { API_URL, api, friendlyError, type StepStatus } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useLoad } from "@/lib/use-load";

type Photo = {
  id: number;
  subject: string | null;
  capture_method: string;
  supersedes_id: number | null;
  quality: { passed: boolean; message: string; looks_like?: number[] } | null;
};

/** Required photos for one step: capture, see why one was rejected, retake, or give a reason. */
export function PhotoCapture({
  sessionId,
  step,
  closed,
  refresh,
  onChanged,
}: {
  sessionId: number;
  step: StepStatus;
  closed: boolean;
  refresh: number;
  onChanged: () => void;
}) {
  const { language } = useSettings();
  const say = (en: string, hi: string) => (language === "hi" ? hi : en);
  const [version, setVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [asking, setAsking] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const list = useLoad<Photo[]>(
    `/task-sessions/${sessionId}/evidence?step_id=${step.step_id}&type=photo&r=${refresh}.${version}`,
  );

  const needed = step.photos ?? [];
  const all = list.data ?? [];
  const replaced = new Set(all.map((p) => p.supersedes_id));
  const photos = all.filter((p) => !replaced.has(p.id));
  const asksPhoto = step.required_evidence_types.includes("photo");
  if (needed.length === 0 && photos.length === 0 && !asksPhoto) return null;

  function done() {
    setVersion((n) => n + 1);
    onChanged();
  }

  async function upload(file: File, subject: string, from: "camera" | "gallery") {
    setBusy(true);
    setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("step_id", step.step_id);
      if (subject) form.append("subject", subject);
      form.append("capture_method", from);
      const response = await fetch(`${API_URL}/task-sessions/${sessionId}/evidence/upload`, {
        method: "POST",
        credentials: "include",
        body: form,
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(body?.detail?.message ?? "Upload failed. Please try again.");
      const quality = (body as Photo).quality;
      if (quality && !quality.passed) setNotice(quality.message);
      else if (quality?.looks_like?.length)
        setNotice(say("Saved. It looks like an earlier photo, please check.", "सेव हो गया। यह पिछली फ़ोटो जैसी दिखती है, जाँच लें।"));
            window.dispatchEvent(new CustomEvent("saarthi:photo", {
        detail: quality && !quality.passed
          ? quality.message
          : say("Photo uploaded and saved. Take it again if it looks wrong.", "फ़ोटो सेव हो गई। गलत लगे तो दोबारा लें।"),
      }));
      done();
    } catch (problem) {
      setNotice(friendlyError(problem));
    }
    setBusy(false);
  }

  async function cannotCapture(subject: string) {
    setBusy(true);
    setNotice("");
    try {
      await api.post(`/task-sessions/${sessionId}/steps/${step.step_id}/photo-exception`, { reason, subject });
      setAsking(null);
      setReason("");
      done();
    } catch (problem) {
      setNotice(friendlyError(problem));
    }
    setBusy(false);
  }

  const picker = (label: string, subject: string, from: "camera" | "gallery", primary = false) => (
    <label className={`btn relative flex-1 cursor-pointer focus-within:outline ${primary ? "btn-primary" : ""}`}>
      {label}
      <input
        type="file"
        accept="image/jpeg,image/png"
        capture={from === "camera" ? "environment" : undefined}
        className="sr-only"
        disabled={busy}
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = ""; // so the same file can be chosen again
          if (file) upload(file, subject, from);
        }}
      />
    </label>
  );

  return (
    <section className="card space-y-3" aria-label={say("Photos", "फ़ोटो")}>
      <h3 className="font-semibold">{say("Photos", "फ़ोटो")}</h3>
      {!closed && needed.length > 0 && (
        <p className="text-xs text-muted">
          {say(
            "Photos are saved as evidence. Location data is removed. Avoid faces and house numbers.",
            "फ़ोटो सबूत के रूप में सेव होती हैं। लोकेशन हटा दी जाती है। चेहरे और मकान नंबर से बचें।",
          )}
        </p>
      )}
            {!closed && needed.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {picker(say("📷 Take photo", "📷 फ़ोटो लें"), "", "camera", true)}
          {picker(say("Gallery", "गैलरी"), "", "gallery")}
        </div>
      )}

      {needed.map((item) => (
        <div key={item.subject} className="space-y-2">
          <p className="flex justify-between gap-2">
            <span className="font-medium">{item.subject}</span>
            <span className={`badge ${item.met ? "bg-ok-soft text-ok" : "bg-warn-soft text-warn"}`}>
              {item.waived ? say("Not captured", "नहीं ली गई") : `${item.met ? "✓ " : ""}${item.have}/${item.need}`}
            </span>
          </p>
          <p className="text-sm text-muted">{(language === "hi" && item.hint_hi) || item.hint}</p>
          {!closed && (
            <div className="flex flex-wrap gap-2">
              {picker(say("📷 Take photo", "📷 फ़ोटो लें"), item.subject, "camera", !item.met)}
              {picker(say("Gallery", "गैलरी"), item.subject, "gallery")}
              {!item.met && (
                <button type="button" className="btn text-sm" onClick={() => setAsking(item.subject)}>
                  {say("Can’t take it", "नहीं ले सकते")}
                </button>
              )}
            </div>
          )}
          {asking === item.subject && (
            <div className="flex gap-2">
              <input
                className="field"
                aria-label={say("Why not?", "क्यों नहीं?")}
                placeholder={say("Why not? (5+ letters)", "क्यों नहीं? (कम से कम 5 अक्षर)")}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || reason.trim().length < 5}
                onClick={() => cannotCapture(item.subject)}
              >
                {say("Save", "सेव करें")}
              </button>
            </div>
          )}
        </div>
      ))}

      {busy && <p role="status">{say("Checking…", "जाँच हो रही है…")}</p>}
      {(notice || list.error) && (
        <p role="alert" className="rounded-lg bg-warn-soft p-3 text-warn">
          {notice || list.error}
        </p>
      )}

      <ul className="grid grid-cols-2 gap-2">
        {photos.map((photo) => (
          <li key={photo.id} className="space-y-1 rounded-lg border border-border p-2 text-sm">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`${API_URL}/evidence/${photo.id}/file?display=true`}
              alt={`${photo.subject ?? "Reference"} photo ${photo.id}`}
              className="aspect-square w-full rounded-md object-cover"
            />
            {photo.capture_method === "pack" ? (
              <p className="text-muted">{say("Reference from task pack", "टास्क पैक से संदर्भ")}</p>
            ) : photo.quality?.passed ? (
              <p className="text-ok">✓ {say("Accepted", "स्वीकार")}</p>
            ) : (
              <p className="text-danger">! {photo.quality?.message}</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
