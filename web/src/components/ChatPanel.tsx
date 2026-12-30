"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api, friendlyError, type FieldRead, type StepStatus } from "@/lib/api";
import type { Item } from "@/components/EvidenceViewer";
import { ChatStepRecords, chatTime } from "@/components/ChatStepRecords";
import { EvidenceGallery } from "@/components/EvidenceGallery";
import type { ChatReply, Message } from "@/lib/phase2-types";
import { VoiceConversation } from "@/components/VoiceConversation";
import { SaarthiOrb } from "@/components/SaarthiOrb";
import { useSettings } from "@/lib/settings";

import { useDraft } from "@/lib/use-draft";
import { useLoad } from "@/lib/use-load";

// The friendly opening is said once, at the first step. After that the steps speak for themselves.
function conversationalPrompt(instruction: string, language: string) {
  const clean = instruction.replace(/^\s*\[\s*[xX]?\s*\]\s*/, "").trim();
  if (!clean) return "";
  if (language === "hi") return `${clean} पूरा होने पर बताएं कि आपने क्या किया या क्या देखा।`;
  const first = clean.charAt(0).toLowerCase() + clean.slice(1);
  return `Please ${first} Tell me what you did or what you observed when you’re ready.`;
}

function pickVoice(lang: string) {
  const voices = window.speechSynthesis.getVoices();
  const exact = lang === "hi" ? "hi-in" : "en-in";
  const start = lang === "hi" ? "hi" : "en";
  return (
    voices.find((v) => v.lang.replace("_", "-").toLowerCase() === exact) ||
    voices.find((v) => v.lang.toLowerCase().startsWith(start)) ||
    null
  );
}

function speakText(textToSpeak: string, lang: string) {
  const synth = window.speechSynthesis;
  if (!synth) return;
  const say = () => {
    const utterance = new SpeechSynthesisUtterance(textToSpeak);
    const voice = pickVoice(lang);
    if (voice) {
      utterance.voice = voice;
      utterance.lang = voice.lang;
    } else {
      utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
    }
    synth.cancel();
    setTimeout(() => synth.speak(utterance), 50); // Chrome can drop speak() right after cancel()
  };
  // Voices load late on the first visit, so wait for them.
  if (synth.getVoices().length) say();
  else synth.addEventListener("voiceschanged", say, { once: true });
}

export function ChatPanel({
  sessionId,
  currentStepId,
  steps,
  evidence,
  fields,
  onRecordsChanged,
  closed,
  instruction,
  refresh,
  onReply,
  capture,
  finish,
}: {
  sessionId: number;
  currentStepId: string;
  steps: StepStatus[];
  evidence: Item[];
  fields: FieldRead[];
  onRecordsChanged: () => void;
  closed: boolean;
  instruction?: string;
  refresh: number;
  onReply: (reply: ChatReply) => void;
  capture?: React.ReactNode;
  finish?: React.ReactNode;
}) {
  const [speaking, setSpeaking] = useState(false);
  const history = useLoad<Message[]>(`/task-sessions/${sessionId}/messages?r=${refresh}`);
  const [text, setText, clearText] = useDraft(`saarthi.chat.${sessionId}`, "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [recentMessages, setRecentMessages] = useState<Message[]>([]);
  const [pendingReply, setPendingReply] = useState<{ text: string; time: string } | null>(null);
  const scrollArea = useRef<HTMLDivElement>(null);
  const wasAtBottom = useRef(true);
  const lastAutoSpoken = useRef("");
  const messages = useMemo(() => {
    const byId = new Map((history.data ?? []).map((item) => [item.id, item]));
    recentMessages.forEach((item) => {
      if (!byId.has(item.id)) byId.set(item.id, item);
    });
    return [...byId.values()].sort((a, b) => a.id - b.id);
  }, [history.data, recentMessages]);

  const { language, readAloud } = useSettings();
  useEffect(() => {
    const area = scrollArea.current;
    if (area && wasAtBottom.current) area.scrollTop = area.scrollHeight;
  }, [messages.length, pendingReply, currentStepId, evidence.length, fields]);

  const stepNumber = steps.findIndex((step) => step.step_id === currentStepId) + 1;
  const started = steps.some((step) => step.state !== "pending");
  const task = (instruction ?? "").replace(/^\s*\[\s*[xX]?\s*\]\s*/, "");
  const greeting = !task
    ? language === "hi" ? "सभी चरण पूरे हो गए हैं।" : "All the steps are done. You can review and submit."
    : language === "hi"
      ? `${started ? "चलिए निरीक्षण जारी रखें।" : "नमस्ते, मैं सारथी हूँ।"} चरण ${stepNumber}: ${task}`
      : `${started ? "Let's continue the inspection." : "Hello, I'm Saarthi. Let's begin your inspection."} Step ${stepNumber}: ${task}`;

  function speak(message: Message) {
    speakText(message.text, message.lang);
  }

  function received(reply: ChatReply) {
    setRecentMessages((old) => [...old, reply.worker_message, reply.copilot_message]);
    setPendingReply(null);
    onReply(reply);
  }

  useEffect(() => {
    if (history.loading) return;
    const currentStepMessages = messages.filter(
      (item) => item.sender === "copilot" && item.step_id === currentStepId,
    );
    const latest = currentStepMessages.at(-1);
    const textToSpeak = latest?.text ?? (instruction ? conversationalPrompt(instruction, language) : undefined);
    if (!textToSpeak) return;
    const key = latest ? `message-${latest.id}` : `instruction-${currentStepId}`;
    if (lastAutoSpoken.current === key) return;
    lastAutoSpoken.current = key;
    if (!readAloud || speaking) return; // voice mode does its own talking
    speakText(textToSpeak, latest?.lang ?? language);
  }, [currentStepId, history.loading, instruction, language, messages, readAloud, speaking]);

  async function send(value: string, typed: boolean) {
    if (!value.trim() || sending) return;
    setSending(true);
    setError("");
    setPendingReply({ text: value.trim(), time: new Date().toISOString() });
    try {
      const reply = await api.post<ChatReply>(`/task-sessions/${sessionId}/messages`, {
        text: value.trim(),
        lang: language,
      });
      if (typed) {
        setText("");
        clearText();
      }
      received(reply);
    } catch (problem) {
      setPendingReply(null);
      setError(friendlyError(problem)); // the typed text stays, so nothing is lost
    }
    setSending(false);
  }

  const bot = (
    <SaarthiOrb size="avatar" />
  );

  function messageTime(value: string) {
    const date = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
    return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(undefined, {
      month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
    });
  }

  function displayText(item: Message) {
    if (item.sender !== "copilot" || item.step_id !== currentStepId || !instruction) return item.text;
    const text = item.text.trim();
    const prompt = instruction.trim();
    if (!prompt || !text.endsWith(prompt)) return item.text;
    return text.slice(0, -prompt.length) + conversationalPrompt(prompt, language);
  }

  return (
    <section aria-label="Conversation" className="task-conversation">
      <div ref={scrollArea} className="task-chat-scroll" onScroll={(event) => {
        const area = event.currentTarget;
        wasAtBottom.current = area.scrollHeight - area.scrollTop - area.clientHeight < 60;
      }}>
        <ol aria-live="polite" className="task-message-list space-y-4">
          {messages.filter((item) => !item.step_id || !steps.some((step) => step.step_id === item.step_id)).map((item) => (
            <li key={item.id} className="task-message-copy">
              <p className="task-message-heading"><strong>{item.sender === "worker" ? "You" : "SAARTHI"}</strong>
                <time dateTime={item.created_at}>{messageTime(item.created_at)}</time></p>
              <p>{item.text}</p>
            </li>
          ))}
          {steps.map((step, index) => {
            const related = messages.filter((item) => item.step_id === step.step_id);
            const hasFiles = evidence.some((item) => item.step_id === step.step_id);
            const hasValues = fields.some((field) => step.field_ids?.includes(field.field_id) && field.value !== null);
            const current = step.step_id === currentStepId;
            if (!current && !related.length && !hasFiles && !hasValues &&
                step.state !== "captured" && step.state !== "skipped_with_reason") return null;
            const title = language === "hi" ? step.instruction_hi || step.instruction : step.instruction;
            return (
              <li key={step.step_id} className="chat-step-group">
                <div className="chat-step-heading">
                  <div className="task-message-heading">
                    <strong>Step {index + 1}</strong>
                    <time dateTime={step.updated_at}>Updated {chatTime(step.updated_at)}</time>
                  </div>
                  <p>{title.replace(/^\s*\[\s*[xX]?\s*\]\s*/, "")}</p>
                  {step.state === "captured" && <span className="text-xs text-ok">✓ Completed</span>}
                  {step.state === "skipped_with_reason" && <span className="text-xs text-muted">Skipped · {step.reason}</span>}
                </div>
                <ol className="task-step-messages space-y-3">
                  {related.map((item) => (
                    <li key={item.id} className={item.sender === "worker" ? "task-worker-message" : "flex gap-3"}>
                      {item.sender !== "worker" && bot}
                      <div className="task-message-copy">
                        <p className="task-message-heading">
                          <strong>{item.sender === "worker" ? "You" : "SAARTHI"}</strong>
                          <time dateTime={item.created_at}>{messageTime(item.created_at)}</time>
                          {item.sender === "copilot" && <button type="button" onClick={() => speak(item)}>↺ Replay</button>}
                        </p>
                        <p>{displayText(item)}</p>
                      </div>
                    </li>
                  ))}
                  {current && pendingReply && (
                    <li className="task-worker-message">
                      <div className="task-message-copy">
                        <p className="task-message-heading"><strong>You</strong>
                          <time dateTime={pendingReply.time}>{chatTime(pendingReply.time)}</time></p>
                        <p>{pendingReply.text}</p>
                        <span className="text-xs text-muted">Sending…</span>
                      </div>
                    </li>
                  )}
                  {current && !closed && instruction && !history.loading &&
                    !related.some((item) => item.sender === "copilot") && (
                    <li className="flex gap-3">
                      {bot}
                      <div className="task-message-copy">
                        <p className="task-message-heading"><strong>SAARTHI</strong>
                          <time dateTime={step.updated_at}>Step updated {chatTime(step.updated_at)}</time></p>
                        <p>{conversationalPrompt(instruction, language)}</p>
                      </div>
                    </li>
                  )}
                </ol>
                <ChatStepRecords sessionId={sessionId} step={step} files={evidence} fields={fields}
                  editable={current && !closed} onChanged={onRecordsChanged} />
                {current && capture}
              </li>
            );
          })}

        </ol>
        {finish}
        {(error || history.error) && (
          <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">{error || history.error}</p>
        )}
      </div>

      {!closed && (
        <div className="task-composer sticky bottom-0 space-y-2 bg-background pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {speaking && (
            <VoiceConversation
              sessionId={sessionId}
              stepId={currentStepId}
              greeting={greeting}
              onReply={received}
              onClose={() => setSpeaking(false)}
            />
          )}
          <form
            className="task-input-form flex items-center gap-2 rounded-full border border-border bg-surface p-1"
            onSubmit={(event) => {
              event.preventDefault();
              send(text, true);
            }}
          >
            <input
              id="chat-input"
              aria-label="Your reply"
              className="task-message-input min-h-11 min-w-0 flex-1 bg-transparent"
              autoComplete="off"
              placeholder="Type your observation or reading…"
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            <button type="button" className="btn" aria-label={speaking ? "Close voice input" : "Open voice input"} aria-pressed={speaking} onClick={() => {
              // Phones only allow speech that starts from a tap.
              if (!speaking) window.speechSynthesis?.speak(new SpeechSynthesisUtterance(" "));
              setSpeaking(!speaking);
            }}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <rect x="9" y="2" width="6" height="13" rx="3" />
                <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8" />
              </svg>
            </button>
            <button type="submit" className="btn btn-primary" aria-label="Send" disabled={sending || !text.trim()}>
              ↑
            </button>
          </form>

        </div>
      )}
      <details className="task-evidence-drawer">
        <summary>Evidence · {evidence.length} records</summary>
        <div className="task-evidence-drawer-content">
          <EvidenceGallery sessionId={sessionId} stepId={currentStepId} items={evidence}
            allSteps closed readOnly refresh={refresh} onChanged={onRecordsChanged} />
        </div>
      </details>
    </section>
  );
}