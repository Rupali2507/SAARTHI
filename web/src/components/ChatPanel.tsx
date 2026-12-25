"use client";

import { useEffect, useRef, useState } from "react";
import { api, friendlyError } from "@/lib/api";
import type { ChatReply, Message } from "@/lib/phase2-types";
import { VoicePanel } from "@/components/VoicePanel";
import { updateSettings, useSettings } from "@/lib/settings";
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

export function ChatPanel({
  sessionId,
  closed,
  instruction,
  refresh,
  onReply,
  onNext,
}: {
  sessionId: number;
  closed: boolean;
  instruction?: string;
  refresh: number;
  onReply: (reply: ChatReply) => void;
  onNext: () => void;
}) {
  const history = useLoad<Message[]>(`/task-sessions/${sessionId}/messages?r=${refresh}`);
  const [text, setText, clearText] = useDraft(`saarthi.chat.${sessionId}`, "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const list = useRef<HTMLOListElement>(null);
  const messages = history.data ?? [];
  const t = useText();
  const { language, readAloud } = useSettings();

  // The server's read-back ends with these words. "Could not hear" keeps the question open.
  const asked = messages
    .filter((m) => m.sender === "copilot" && !/could not hear|साफ़ नहीं सुन/.test(m.text))
    .at(-1)?.text;
  const confirming = !!asked && /Say yes or no\.$|हाँ या नहीं बोलें।$/.test(asked);

  function speak(message: Message) {
    if (!window.speechSynthesis) return;
    const utterance = new SpeechSynthesisUtterance(message.text);
    utterance.lang = message.lang === "en" ? "en-IN" : "hi-IN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  function received(reply: ChatReply) {
    if (readAloud) speak(reply.copilot_message);
    onReply(reply);
  }

  // Keep the newest message in view without scrolling the whole page.
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [messages.length]);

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

  return (
    <section aria-labelledby="chat-title" className="card space-y-3">
      <h2 id="chat-title" className="text-lg font-semibold">
        Copilot
      </h2>

      <ol ref={list} aria-live="polite" className="max-h-80 space-y-2 overflow-y-auto">
        {!history.loading && messages.length === 0 && (
          <li className="rounded-lg bg-info-soft p-3">
            {instruction ?? "Type your observation, or ask what is needed."}
          </li>
        )}
        {messages.map((item) => (
          <li
            key={item.id}
            className={`w-fit max-w-[85%] rounded-lg p-3 ${
              item.sender === "worker" ? "ml-auto bg-brand text-brand-contrast" : "bg-info-soft"
            }`}
          >
            <span className="sr-only">{item.sender === "worker" ? "You: " : "Copilot: "}</span>
            {item.text}
          </li>
        ))}
      </ol>

      {(error || history.error) && (
        <p role="alert" className="rounded-lg bg-danger-soft p-3 text-danger">
          {error || history.error}
        </p>
      )}

      {!closed && (
        <>
          {confirming && (
            <div className="flex gap-2">
              <button type="button" className="btn btn-primary flex-1" disabled={sending} onClick={() => send("yes", false)}>
                {t("Yes, correct")}
              </button>
              <button type="button" className="btn flex-1" disabled={sending} onClick={() => send("no", false)}>
                {t("No")}
              </button>
            </div>
          )}
          <VoicePanel sessionId={sessionId} onReply={received} onNext={onNext} />
          {messages.some((m) => m.sender === "worker") && (
            <button
              type="button"
              className="btn text-sm"
              onClick={() => {
                setText(messages.filter((m) => m.sender === "worker").at(-1)?.text ?? "");
                document.getElementById("chat-input")?.focus();
              }}
            >
              Edit what I said
            </button>
          )}
          <button
            type="button"
            className="btn text-sm"
            aria-pressed={readAloud}
            onClick={() => {
              window.speechSynthesis?.cancel();
              updateSettings({ readAloud: !readAloud });
            }}
          >
            Read replies aloud: {readAloud ? "On" : "Off"}
          </button>
          <div className="flex flex-wrap gap-2">
            {QUICK_REPLIES.map((quick) => (
              <button
                key={quick.text}
                type="button"
                className="btn text-sm"
                disabled={sending}
                onClick={() => send(quick.text, false)}
              >
                {t(quick.label)}
              </button>
            ))}
          </div>
          <form
            className="flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              send(text, true);
            }}
          >
            <label htmlFor="chat-input" className="sr-only">
              Your reply
            </label>
            <input
              id="chat-input"
              className="field"
              autoComplete="off"
              placeholder="Type your reply"
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            <button type="submit" className="btn btn-primary" disabled={sending || !text.trim()}>
              {sending ? "Sending…" : t("Send")}
            </button>
          </form>
        </>
      )}
    </section>
  );
}