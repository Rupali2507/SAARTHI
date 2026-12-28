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

function speakText(textToSpeak: string, lang: string) {
  if (!window.speechSynthesis) return;
  const utterance = new SpeechSynthesisUtterance(textToSpeak);
  utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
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
  canUpload,
  onUpload,
  onFlag,
}: {
  sessionId: number;
  currentStepId: string;
  closed: boolean;
  instruction?: string;
  refresh: number;
  onReply: (reply: ChatReply) => void;
  onNext: () => void;
  card: React.ReactNode;
  canUpload: boolean;
  onUpload: () => void;
  onFlag?: () => void;
}) {
  const [speaking, setSpeaking] = useState(false);
  const history = useLoad<Message[]>(`/task-sessions/${sessionId}/messages?r=${refresh}`);
  const [text, setText, clearText] = useDraft(`saarthi.chat.${sessionId}`, "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const list = useRef<HTMLOListElement>(null);
  const lastAutoSpoken = useRef("");
  const messages = useMemo(() => history.data ?? [], [history.data]);
  const t = useText();
  const { language, readAloud } = useSettings();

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

  // Keep the newest message in view without scrolling the whole page.
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [messages.length]);

  useEffect(() => {
    if (!readAloud || history.loading) return;
    const currentStepMessages = messages.filter(
      (item) => item.sender === "copilot" && item.step_id === currentStepId,
    );
    const latest = currentStepMessages.at(-1);
    const textToSpeak = latest?.text ?? instruction;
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

  return (
    <section aria-label="Conversation" className="task-conversation space-y-4">
      <ol ref={list} aria-live="polite" className="task-message-list max-h-[50dvh] space-y-4 overflow-y-auto">
        {messages.map((item) =>
          item.sender === "worker" ? (
            <li key={item.id} className="ml-auto w-fit max-w-[85%] rounded-2xl border border-border bg-info-soft p-3">
              <p className="font-mono text-xs text-muted">You</p>
              {item.text}
            </li>
          ) : (
            <li key={item.id} className="flex gap-3">
              {bot}
              <div>
                <p className="text-sm font-semibold">
                  SAARTHI{" "}
                  <button type="button" className="ml-2 text-xs text-muted" onClick={() => speak(item)}>
                    ↺ Replay
                  </button>
                </p>
                <p>{item.text}</p>
              </div>
            </li>
          ),
        )}
        {!history.loading && instruction && !hasCurrentStepMessage && (
          <li className="flex gap-3">
            {bot}
            <div>
              <p className="text-sm font-semibold">SAARTHI</p>
              <p>{instruction}</p>
            </div>
          </li>
        )}
      </ol>

      <div className="task-step-prompt sm:pl-11">{card}</div>

      {(error || history.error) && (
        <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          {error || history.error}
        </p>
      )}

      {!closed && (
        <div className="task-composer sticky bottom-0 space-y-2 bg-background pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          <div className="task-quick-actions flex gap-2 overflow-x-auto">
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

          <div className="task-input-modes flex gap-2" role="group" aria-label="Input mode">
            {[false, true].map((voice) => (
              <button key={String(voice)} type="button" aria-pressed={speaking === voice} className={`btn text-sm ${speaking === voice ? "btn-primary" : ""}`} onClick={() => setSpeaking(voice)}>
                {voice ? "🎤 Speak" : "⌨ Type"}
              </button>
            ))}
          </div>

          {speaking && <VoicePanel sessionId={sessionId} onReply={received} onNext={onNext} />}

          <form
            className="task-input-form flex items-center gap-2 rounded-full border border-border bg-surface p-1"
            onSubmit={(event) => {
              event.preventDefault();
              send(text, true);
            }}
          >
            {canUpload && (
              <button type="button" className="btn" aria-label="Add photo" onClick={onUpload}>
                +
              </button>
            )}
            <input
              id="chat-input"
              aria-label="Your reply"
              className="task-message-input min-h-11 min-w-0 flex-1 bg-transparent"
              autoComplete="off"
              placeholder="Type your observation or reading…"
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            <button type="submit" className="btn btn-primary" aria-label={t("Send")} disabled={sending || !text.trim()}>
              ↑
            </button>
          </form>

          <div className="task-composer-tools flex flex-wrap justify-center gap-4 text-sm text-muted">
            {canUpload && (
              <button type="button" className="tap" onClick={onUpload}>
                📷 Upload photo
              </button>
            )}
            {onFlag && (
              <button type="button" className="tap" onClick={onFlag}>
                ⚑ {t("Something is wrong")}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
