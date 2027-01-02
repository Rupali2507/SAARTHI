"use client";

import { useLoad } from "@/lib/use-load";

export type Review = { decision: "accepted" | "needs_changes"; comment: string } | null;

/** The reviewer's latest decision on one task. */
export function ReviewNote({ sessionId }: { sessionId: number }) {
  const review = useLoad<Review>(`/task-sessions/${sessionId}/review`).data;
  if (!review) return null;
  const ok = review.decision === "accepted";
  return (
    <p className={`rounded-lg p-3 text-sm ${ok ? "bg-ok-soft" : "bg-warn-soft"}`}>
      <strong>{ok ? "✓ Accepted" : "! Changes needed"}:</strong> {review.comment}
    </p>
  );
}
