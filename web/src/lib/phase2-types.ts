import type { TaskSessionDetail } from "./api";

export type Message = {
  id: number;
  sender: "worker" | "copilot";
  text: string;
  lang: string;
  step_id: string | null;
  intent: string | null;
  created_at: string;
};

export type ChatReply = {
  worker_message: Message;
  copilot_message: Message;
  session: TaskSessionDetail;
};

export type Observation = {
  id: number;
  version: number;
  value: string | null;
  status: string;
  reason: string | null;
  superseded: boolean;
  evidence_ids: number[];
};

export type Evidence = {
  id: number;
  type: string;
  capture_method: string;
  content: string | null;
  sha256: string | null;
};

export type AuditCheck = { valid: boolean; entries: number; broken_at: number | null };