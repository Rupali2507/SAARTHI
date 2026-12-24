"use client";

import { useEffect, useRef, useState } from "react";
import { api, friendlyError } from "@/lib/api";
import type { ChatReply, Message } from "@/lib/phase2-types";
import { useDraft } from "@/lib/use-draft";
import { useLoad } from "@/lib/use-load";

// These phrases match the server's intent rules, so each button does exactly one thing.
const QUICK_REPLIES = [
  { label: "Repeat", text: "repeat" },
  { label: "What is needed?", text: "what is needed" },
  { label: "I don't know", text: "I don't know" },
  { label: "That was wrong", text: "that was wrong" },
];

export function ChatPanel({
  sessionId,
  closed,
  instruction,
  refresh,
  onReply,
}: {
  sessionId: number;
  closed: boolean;
  instruction?: string;
  refresh: number;
  onReply: (reply: ChatReply) => void;
}) {
  const history = useLoad<Message[]>(`/task-sessions/${sessionId}/messages?r=${refresh}`);
  const [text, setText, clearText] = useDraft(`saarthi.chat.${sessionId}`, "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const list = useRef<HTMLOListElement>(null);
  const messages = history.data ?? [];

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
        lang: "auto",
      });
      if (typed) {
        setText("");
        clearText();
      }
      onReply(reply);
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
          <div className="flex flex-wrap gap-2">
            {QUICK_REPLIES.map((quick) => (
              <button
                key={quick.text}
                type="button"
                className="btn text-sm"
                disabled={sending}
                onClick={() => send(quick.text, false)}
              >
                {quick.label}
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
              {sending ? "Sending…" : "Send"}
            </button>
          </form>
        </>
      )}
    </section>
  );
}