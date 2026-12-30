"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api, friendlyError } from "@/lib/api";
import type { ChatReply, Message } from "@/lib/phase2-types";
import { VoicePanel } from "@/components/VoicePanel";
import { SaarthiOrb } from "@/components/SaarthiOrb";
import { useSettings } from "@/lib/settings";
import { useText } from "@/lib/text";
import { useDraft } from "@/lib/use-draft";
import { useLoad } from "@/lib/use-load";

// These phrases match the server's intent rules, so each button does exactly one thing.
const QUICK_REPLIES = [
  { label: "Repeat", text: "repeat" },
  { label: "What is needed?", text: "what is needed" },
  { label: "I don't know", text: "I don't know" },
  { label: "That was wrong", text: "that was wrong" },
  { label: "Go back", text: "go back" },
];

function conversationalPrompt(instruction: string, language: string) {
  const clean = instruction.replace(/^\s*\[\s*[xX]?\s*\]\s*/, "").trim();
  if (!clean) return "";
  if (language === "hi") return `आइए, इस चरण को साथ मिलकर पूरा करें। ${clean}`;
  const first = clean.charAt(0).toLowerCase() + clean.slice(1);
  return `Let’s work through this together. Please ${first}`;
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
  closed,
  instruction,
  refresh,
  onReply,
  onNext,
  card,
  onFlag,
  completedSteps,
  children,
}: {
  sessionId: number;
  currentStepId: string;
  closed: boolean;
  instruction?: string;
  refresh: number;
  onReply: (reply: ChatReply) => void;
  onNext: () => void;
  card: React.ReactNode;
  onFlag?: () => void;
  completedSteps: { id: string; instruction: string; skipped: boolean; reason: string | null }[];
  children?: React.ReactNode;
}) {
  const [speaking, setSpeaking] = useState(false);
  const history = useLoad<Message[]>(`/task-sessions/${sessionId}/messages?r=${refresh}`);
  const [text, setText, clearText] = useDraft(`saarthi.chat.${sessionId}`, "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const activeCard = useRef<HTMLDivElement>(null);
  const previousStep = useRef(currentStepId);
  const lastAutoSpoken = useRef("");
  const messages = useMemo(() => history.data ?? [], [history.data]);
  const t = useText();
  const { language, readAloud } = useSettings();

  useEffect(() => {
    if (previousStep.current !== currentStepId) {
      previousStep.current = currentStepId;
      activeCard.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [currentStepId]);

  // The server's read-back ends with these words. "Could not hear" keeps the question open.
  const asked = messages
    .filter((m) => m.sender === "copilot" && !/could not hear|साफ़ नहीं सुन/.test(m.text))
    .at(-1)?.text;
  const confirming = !!asked && /Say yes or no\.$|हाँ या नहीं बोलें।$/.test(asked);

  function speak(message: Message) {
    speakText(message.text, message.lang);
  }

  function received(reply: ChatReply) {
    onReply(reply);
  }

  useEffect(() => {
    if (!readAloud || history.loading) return;
    const currentStepMessages = messages.filter(
      (item) => item.sender === "copilot" && item.step_id === currentStepId,
    );
    const latest = currentStepMessages.at(-1);
    const textToSpeak = latest?.text ?? (instruction ? conversationalPrompt(instruction, language) : undefined);
    if (!textToSpeak) return;
    const key = latest ? `message-${latest.id}` : `instruction-${currentStepId}`;
    if (lastAutoSpoken.current === key) return;
    lastAutoSpoken.current = key;
    speakText(textToSpeak, latest?.lang ?? language);
  }, [currentStepId, history.loading, instruction, language, messages, readAloud]);

  const hasCurrentStepMessage = messages.some(
    (item) => item.sender === "copilot" && item.step_id === currentStepId,
  );

  async function send(value: string, typed: boolean) {
    if (!value.trim() || sending) return;
    setSending(true);
    setError("");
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
      setError(friendlyError(problem)); // the typed text stays, so nothing is lost
    }
    setSending(false);
  }

  const bot = (
    <SaarthiOrb size="avatar" />
  );

  function renderMessage(item: Message) {
    return (
          item.sender === "worker" ? (
            <li key={item.id} className="ml-auto w-fit max-w-[85%] rounded-2xl border border-border bg-info-soft p-3">
              <p className="font-mono text-xs text-muted">You</p>
              {item.text}
            </li>
          ) : (
            <li key={item.id} className="flex gap-3">
              {bot}
              <div className="task-message-copy">
                <p className="text-sm font-semibold">
                  SAARTHI{" "}
                  <button type="button" className="ml-2 text-xs text-muted" onClick={() => speak(item)}>
                    ↺ Replay
                  </button>
                </p>
                <p>{item.step_id === currentStepId && instruction && item.text.trim() === instruction.trim()
                  ? conversationalPrompt(instruction, language)
                  : item.text}</p>
              </div>
            </li>
          )
    );
  }

  return (
    <section aria-label="Conversation" className="task-conversation">
      <div className="task-chat-scroll">
      <ol aria-live="polite" className="task-message-list space-y-4">
        {completedSteps.map((step) => {
          const related = messages.filter((item) => item.step_id === step.id);
          return (
            <li key={step.id} className="task-history-step">
              <ol className="task-history-messages space-y-4">
                {related.filter((item) => item.sender !== "worker").map(renderMessage)}
              </ol>
              <div className="task-completed-card">
                <p className="task-completed-label">
                  <span aria-hidden="true">{step.skipped ? "–" : "✓"}</span>
                  {step.skipped ? "Skipped with reason" : "Completed"}
                </p>
                <p>{step.instruction.replace(/^\s*\[\s*[xX]?\s*\]\s*/, "")}</p>
                {step.reason && <p className="text-muted">Reason: {step.reason}</p>}
                {related.filter((item) => item.sender === "worker").map((item) => (
                  <p key={item.id} className="task-recorded-response"><strong>Your response:</strong> {item.text}</p>
                ))}
              </div>
            </li>
          );
        })}
        {messages.filter((item) => !item.step_id || item.step_id === currentStepId).map(renderMessage)}
        {!history.loading && instruction && !hasCurrentStepMessage && (
          <li className="flex gap-3">
            {bot}
            <div className="task-message-copy">
              <p className="text-sm font-semibold">SAARTHI</p>
              <p>{conversationalPrompt(instruction, language)}</p>
            </div>
          </li>
        )}
      </ol>

      <div ref={activeCard} className="task-step-prompt sm:pl-11">
        <div className="task-action-card">
          {card}
      {!closed && (
        <div className="task-quick-actions flex flex-wrap gap-2">
            {confirming && (
              <>
                <button type="button" className="btn btn-primary shrink-0 text-sm" disabled={sending} onClick={() => send("yes", false)}>
                  {t("Yes, correct")}
                </button>
                <button type="button" className="btn shrink-0 text-sm" disabled={sending} onClick={() => send("no", false)}>
                  {t("No")}
                </button>
              </>
            )}
            {QUICK_REPLIES.map((quick) => (
              <button key={quick.text} type="button" className="btn shrink-0 text-sm" disabled={sending} onClick={() => send(quick.text, false)}>
                {t(quick.label)}
              </button>
            ))}
            {messages.some((m) => m.sender === "worker") && (
              <button
                type="button"
                className="btn shrink-0 text-sm"
                onClick={() => {
                  setSpeaking(false);
                  setText(messages.filter((m) => m.sender === "worker").at(-1)?.text ?? "");
                }}
              >
                Edit what I said
              </button>
            )}
          </div>
      )}

          {!closed && onFlag && <button type="button" className="btn" onClick={onFlag}>⚑ {t("Something is wrong")}</button>}
        </div>
      </div>


      {(error || history.error) && (
        <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          {error || history.error}
        </p>
      )}
      {children}
      </div>

      {!closed && (
        <div className="task-composer sticky bottom-0 space-y-2 bg-background pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {speaking && <VoicePanel sessionId={sessionId} onReply={received} onNext={onNext} />}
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
            <button type="button" className="btn" aria-label={speaking ? "Close voice input" : "Open voice input"} aria-pressed={speaking} onClick={() => setSpeaking(!speaking)}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <rect x="9" y="2" width="6" height="13" rx="3" />
                <path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3M8 22h8" />
              </svg>
            </button>
            <button type="submit" className="btn btn-primary" aria-label={t("Send")} disabled={sending || !text.trim()}>
              ↑
            </button>
          </form>

        </div>
      )}
    </section>
  );
}

