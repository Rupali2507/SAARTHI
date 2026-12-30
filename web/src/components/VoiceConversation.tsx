"use client";

import { useEffect, useRef, useState } from "react";
import { API_URL, api, friendlyError } from "@/lib/api";
import type { ChatReply, Evidence } from "@/lib/phase2-types";
import { useSettings } from "@/lib/settings";

type Phase = "starting" | "speaking" | "listening" | "thinking";
const LABEL: Record<Phase, string> = {
  starting: "Starting…",
  speaking: "SAARTHI is speaking. Tap to interrupt.",
  listening: "Listening…",
  thinking: "Thinking…",
};

/** Resolves when the speech ends. The timer covers browsers that never report the end. */
function say(text: string, lang: string) {
  return new Promise<void>((resolve) => {
    const synth = window.speechSynthesis;
    if (!synth) return resolve();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
    const timer = setTimeout(resolve, 3000 + text.length * 120);
    utterance.onend = utterance.onerror = () => {
      clearTimeout(timer);
      resolve();
    };
    synth.cancel();
    setTimeout(() => synth.speak(utterance), 50);
  });
}

/** Records one turn: starts listening, ends after a pause. Null if nobody spoke. */
function hear(stream: MediaStream, analyser: AnalyserNode, alive: () => boolean) {
  return new Promise<Blob | null>((resolve) => {
    const recorder = new MediaRecorder(stream);
    const parts: Blob[] = [];
    const samples = new Float32Array(analyser.fftSize);
    const began = Date.now();
    let noise = 0.01;
    let spokeAt = 0;
    let loudFor = 0;
    let quietSince = 0;
    const timer = setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      const volume = Math.sqrt(samples.reduce((sum, s) => sum + s * s, 0) / samples.length);
      const now = Date.now();
      const loud = volume > Math.max(0.02, noise * 3);
      if (loud) {
        loudFor += 100;
        quietSince = 0;
        if (loudFor >= 300) spokeAt ||= now; // ignores a single click or bump
      } else {
        loudFor = 0;
        noise = noise * 0.9 + volume * 0.1;
        quietSince ||= now;
      }
      const paused = spokeAt && quietSince && now - quietSince > 1400;
      const tooLong = now - began > (spokeAt ? 45_000 : 15_000);
      if (!alive() || paused || tooLong) recorder.stop();
    }, 100);
    recorder.ondataavailable = (event) => parts.push(event.data);
    recorder.onstop = () => {
      clearInterval(timer);
      const type = recorder.mimeType.startsWith("audio/") ? recorder.mimeType : "audio/webm";
      resolve(spokeAt && alive() ? new Blob(parts, { type }) : null);
    };
    recorder.start();
  });
}

export function VoiceConversation({
  sessionId,
  stepId,
  greeting,
  onReply,
  onClose,
}: {
  sessionId: number;
  stepId: string;
  greeting: string;
  onReply: (reply: ChatReply) => void;
  onClose: () => void;
}) {
  const { language } = useSettings();
  const [phase, setPhase] = useState<Phase>("starting");
  const [caption, setCaption] = useState(greeting);
  const [error, setError] = useState("");
  // The loop runs once, so it reads the newest props from here.
  const latest = useRef({ stepId, greeting, language, onReply });
  useEffect(() => {
    latest.current = { stepId, greeting, language, onReply };
  });

  const notice = useRef("");
  useEffect(() => {
    const onPhoto = (event: Event) => {
      notice.current = (event as CustomEvent<string>).detail;
    };
    window.addEventListener("saarthi:photo", onPhoto);
    return () => window.removeEventListener("saarthi:photo", onPhoto);
  }, []);

  useEffect(() => {
    let on = true;
    const alive = () => on;
    let stream: MediaStream | undefined;
    let audio: AudioContext | undefined;

    async function talk() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true },
        });
      } catch {
        setError("Microphone not available. Allow access, or type below.");
        return;
      }
      if (!on) return stream.getTracks().forEach((track) => track.stop());
      audio = new AudioContext();
      await audio.resume();
      const analyser = audio.createAnalyser();
      audio.createMediaStreamSource(stream).connect(analyser);

      setPhase("speaking");
      await say(latest.current.greeting, latest.current.language);
      let failures = 0;
      while (on) {
        if (notice.current) {
          const text = notice.current;
          notice.current = "";
          setCaption(text);
          setPhase("speaking");
          await say(text, latest.current.language);
          continue;
        }
        setPhase("listening");
        const clip = await hear(stream, analyser, () => alive() && !notice.current);
        if (!on) return;
        if (!clip) continue;
        setPhase("thinking");
        try {
          const form = new FormData();
          form.append("file", clip, "note");
          form.append("step_id", latest.current.stepId);
          const response = await fetch(`${API_URL}/task-sessions/${sessionId}/evidence/upload`, {
            method: "POST",
            credentials: "include",
            body: form,
          });
          if (!response.ok) {
            const body = await response.json().catch(() => null);
            throw new Error(body?.detail?.message ?? "Upload failed.");
          }
          const evidence = (await response.json()) as Evidence;
          const reply = await api.post<ChatReply>(`/task-sessions/${sessionId}/messages/voice`, {
            evidence_id: evidence.id,
            lang: latest.current.language,
          });
          latest.current.onReply(reply); // shows both messages in the chat
          if (!on) return;
          failures = 0;
          setError("");
          setCaption(reply.copilot_message.text);
          setPhase("speaking");
          await say(reply.copilot_message.text, reply.copilot_message.lang);
        } catch (problem) {
          if (!on) return;
          setError(friendlyError(problem));
          if (++failures >= 3) {
            setError("Voice keeps failing. Please type, or switch the microphone on again.");
            stream.getTracks().forEach((track) => track.stop());
            return;
          }
        }
      }
    }
    talk();

    return () => {
      on = false;
      window.speechSynthesis?.cancel();
      stream?.getTracks().forEach((track) => track.stop());
      audio?.close();
    };
  }, [sessionId]);

  return (
    <div className="space-y-2 rounded-2xl border border-accent p-3 text-center">
      <button
        type="button"
        className={`btn btn-primary !size-16 !rounded-full ${phase === "listening" ? "animate-pulse" : ""}`}
        aria-label="Interrupt SAARTHI"
        onClick={() => window.speechSynthesis?.cancel()}
      >
        {phase === "listening" ? "🎙" : phase === "speaking" ? "🔊" : "…"}
      </button>
      <p role="status" className="text-sm font-medium">{LABEL[phase]}</p>
      <p className="text-sm text-muted">{caption}</p>
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
      <button type="button" className="btn" onClick={onClose}>
        Turn microphone off
      </button>
      <p className="text-xs text-muted">Each thing you say is saved as evidence and may be sent to Groq.</p>
    </div>
  );
}