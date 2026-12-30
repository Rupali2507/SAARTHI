"use client";

import { useEffect, useRef, useState } from "react";
import { API_URL, api, friendlyError } from "@/lib/api";
import type { ChatReply, Evidence } from "@/lib/phase2-types";
import { useSettings } from "@/lib/settings";

/** Record, play back, send. The server decides whether the recording is clear enough. */
export function VoicePanel({
  sessionId,
  onReply,
  onNext,
}: {
  sessionId: number;
  onReply: (reply: ChatReply) => void;
  onNext: () => void;
}) {
  const { language } = useSettings();
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [level, setLevel] = useState(0);
  const [clip, setClip] = useState<{ blob: Blob; url: string } | null>(null);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const starting = useRef(false);
  const pressedAt = useRef(0);

  // Leaving the screen must release the microphone, without sending anything.
  useEffect(
    () => () => {
      const active = recorder.current;
      if (!active) return;
      active.onstop = null;
      active.stream.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  async function send(blob: Blob) {
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", blob, "note");
      const response = await fetch(`${API_URL}/task-sessions/${sessionId}/evidence/upload`, {
        method: "POST",
        credentials: "include",
        body: form,
      });
      if (!response.ok) {
        const { detail } = await response.json().catch(() => ({ detail: null }));
        throw new Error(detail?.message ?? "Upload failed. Please type your answer.");
      }
      const evidence = (await response.json()) as Evidence;
      // "Next" only moves the screen, so it never reaches the chat as an answer.
      const heard = await api.post<{ transcript: { text: string; quality?: { passed: boolean } } | null }>(
        `/task-sessions/${sessionId}/transcribe`,
        { evidence_id: evidence.id, lang: language },
      );
      const words = heard.transcript?.text.toLowerCase().replace(/[.,!?।]/g, "").trim() ?? "";
      if (heard.transcript?.quality?.passed && /^(next|next step|aage|agla|आगे|अगला)$/.test(words)) {
        onNext();
        setBusy(false);
        return;
      }
      onReply(
        await api.post<ChatReply>(`/task-sessions/${sessionId}/messages/voice`, {
          evidence_id: evidence.id,
          lang: language,
        }),
      );
    } catch (problem) {
      setError(`${friendlyError(problem)} You can also type below.`);
    }
    setBusy(false);
  }

  async function start() {
    if (starting.current || busy) return;
    starting.current = true;
    setError("");
    window.speechSynthesis?.cancel();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const audio = new AudioContext();
      const analyser = audio.createAnalyser();
      audio.createMediaStreamSource(stream).connect(analyser);
      const samples = new Uint8Array(analyser.fftSize);
      const meter = setInterval(() => {
        analyser.getByteTimeDomainData(samples);
        setLevel(Math.min(100, Math.max(...samples.map((s) => Math.abs(s - 128))) * 1.6));
      }, 100);
      const active = new MediaRecorder(stream);
      const parts: Blob[] = [];
      const cap = setTimeout(() => active.state === "recording" && active.stop(), 60_000);
      active.ondataavailable = (event) => parts.push(event.data);
      active.onstop = () => {
        clearInterval(meter);
        clearTimeout(cap);
        audio.close();
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
// Some browsers leave the type blank or say "video/webm" for audio.
        const kind = active.mimeType.startsWith("audio/") ? active.mimeType : "audio/webm";
        const blob = new Blob(parts, { type: kind });
        setClip((old) => {
          if (old) URL.revokeObjectURL(old.url);
          return { blob, url: URL.createObjectURL(blob) };
        });
        send(blob);
      };
      active.start();
      recorder.current = active;
      setRecording(true);
    } catch {
      setError("Microphone not available. Allow access (needs HTTPS or localhost), or type below.");
    }
    starting.current = false;
  }

  const stop = () => recorder.current?.state === "recording" && recorder.current.stop();

  return (
    <div className="space-y-2 text-center">
      <button
        type="button"
        className="btn btn-primary !size-20 !rounded-full text-sm"
        disabled={busy}
        aria-pressed={recording}
        onPointerDown={() => {
          if (recording) return stop();
          pressedAt.current = Date.now();
          start();
        }}
        // Held for a while: releasing stops. A quick tap: tap again to stop.
        onPointerUp={() => Date.now() - pressedAt.current > 600 && stop()}
        onClick={(event) => {
          // Keyboard only (pointer taps are handled above).
          if (event.detail === 0) void (recording ? stop() : start());
        }}
      >
        {busy ? "Sending…" : recording ? "■ Stop" : "🎤 Speak"}
      </button>
      {recording && (
        <meter aria-label="Microphone level" className="block w-full" min={0} max={100} value={level} />
      )}
      {clip && !recording && <audio controls src={clip.url} className="w-full" />}
      {error && (
        <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          {error}
        </p>
      )}
      {error && clip && !busy && (
        <button type="button" className="btn" onClick={() => send(clip.blob)}>
          Send recording again
        </button>
      )}
      <p className="text-xs text-muted">Your recording is saved as evidence and may be sent to Groq to be transcribed.</p>
    </div>
  );
}
