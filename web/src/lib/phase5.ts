// Extracted values and the evidence behind them (Phase 5).
import type { FieldRead } from "./api";

export type Box = [number, number, number, number]; // left, top, width, height (0 to 1)

export type Locator = {
  start_s?: number;
  end_s?: number;
  page?: number;
  box?: Box;
  from?: string; // "photo_description": a vision model wrote the text
};

export type Candidate = {
  id: number;
  field_id: string;
  value: string;
  unit: string | null;
  evidence_id: number;
  quote: string;
  locator: Locator;
  extractor: string;
  status: "pending" | "accepted" | "edited" | "rejected";
};

export type EvidenceRow = {
  id: number;
  type: string;
  capture_method: string;
  content: string | null;
  supersedes_id: number | null;
  quality: { passed: boolean } | null;
  transcript: object | null;
  ocr: object | null;
};

export type Gap = {
  field_id: string;
  step_id: string | null;
  candidate_ids: number[];
  question: string;
};

const clock = (seconds: number) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

/** "Voice 00:12–00:15", "Photo #4 · box", "Typed #7". */
export function sourceLabel(id: number, type: string | undefined, where?: Locator) {
  if (type === "audio") {
    const time =
      where?.start_s != null ? ` ${clock(where.start_s)}–${clock(Math.ceil(where.end_s ?? where.start_s))}` : "";
    return `Voice #${id}${time}`;
  }
  if (type === "photo") {
    const part = where?.box ? " · box" : where?.from ? " · AI description" : "";
    return `Photo #${id}${part}`;
  }
  if (type === "document") return `Document #${id}${where?.page ? ` · page ${where.page}` : ""}`;
  return `${type === "note" ? "Note" : "Typed"} #${id}`;
}

export type BoardStatus = "conflicting" | "not_observed" | "confirmed" | "unverified" | "missing";

// A symbol and a word, so meaning never depends on colour alone.
export const BOARD_LOOK: Record<BoardStatus, { symbol: string; label: string; tone: string }> = {
  confirmed: { symbol: "✓", label: "Confirmed", tone: "bg-ok-soft text-ok" },
  unverified: { symbol: "?", label: "Unverified", tone: "bg-warn-soft text-warn" },
  missing: { symbol: "○", label: "Missing", tone: "bg-danger-soft text-danger" },
  conflicting: { symbol: "≠", label: "Values differ", tone: "bg-danger-soft text-danger" },
  not_observed: { symbol: "⊘", label: "Not observed", tone: "bg-info-soft" },
};

/** What the board shows. A found but unconfirmed value is "unverified", never saved. */
export function boardStatus(field: FieldRead, found: Candidate[]): BoardStatus {
  if (field.status === "not_observed") return "not_observed";
  const same = (value: string) => value.trim().toLowerCase();
  const values = new Set(found.filter((c) => c.status === "pending").map((c) => same(c.value)));
  if (field.value !== null) values.add(same(field.value));
  if (field.status === "conflicting" || values.size > 1) return "conflicting";
  if (field.value !== null) return field.status === "confirmed" ? "confirmed" : "unverified";
  return found.some((c) => c.status === "pending") ? "unverified" : "missing";
}