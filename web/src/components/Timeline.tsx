"use client";

import type { TimelineEntry } from "@/lib/api";
import { useLoad } from "@/lib/use-load";

function clock(value: string) {
  // The server sends UTC without a marker. Add it so the phone shows local time.
  const text = /[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`;
  return new Date(text).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

/** The latest things that happened in this task. `refresh` changes after every action. */
export function Timeline({ sessionId, refresh }: { sessionId: number; refresh: number }) {
  const timeline = useLoad<TimelineEntry[]>(`/task-sessions/${sessionId}/timeline?r=${refresh}`);
  const latest = [...(timeline.data ?? [])].reverse().slice(0, 6);

  if (timeline.error) return <p className="text-sm text-danger">{timeline.error}</p>;
  if (latest.length === 0) return <p className="text-sm text-muted">Nothing yet.</p>;

  return (
    <ul className="space-y-1 text-sm">
      {latest.map((entry, index) => (
        <li key={`${entry.created_at}-${index}`} className="flex gap-3">
          <span className="w-20 shrink-0 whitespace-nowrap text-muted">{clock(entry.created_at)}</span>
          <span>{entry.description}</span>
        </li>
      ))}
    </ul>
  );
}