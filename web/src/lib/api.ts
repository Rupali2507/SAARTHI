// Talks to the FastAPI backend. Every screen goes through this one file.

// Route browser API requests through Next so session cookies stay same-origin.
export const API_URL = "/api";

export type Worker = {
  id: number;
  name: string;
  phone: string;
  role: string;
  is_active: boolean;
};

export type AuthUser = {
  id: number;
  name: string;
  phone: string;
  role: "worker" | "reviewer";
  is_demo: boolean;
};

export type TaskPackSummary = {
  id: number;
  pack_id: string;
  version: number;
  title: string;
};

export type TaskSessionSummary = {
  id: number;
  worker_id: number;
  task_pack_id: number;
  status: string;
  started_at: string | null;
  completed_at: string | null;
};

export type PhotoProgress = {
  subject: string;
  hint: string | null;
  hint_hi: string | null;
  need: number;
  have: number;
  waived: boolean;
  met: boolean;
};

export type StepStatus = {
  step_id: string;
  instruction: string;
  instruction_hi?: string | null;
  required_evidence_types: string[];
  state: string;
  mandatory: boolean;
  locked: boolean;
  locked_by: string[];
  field_ids?: string[];
  reason: string | null;
  updated_at: string;
  photos?: PhotoProgress[];
};

export type TaskSessionDetail = TaskSessionSummary & {
  current_step_id: string | null;
  progress: { captured: number; total: number; mandatory_pending: number };
  steps: StepStatus[];
};

export type FieldRead = {
  field_id: string;
  label: string;
  type: string;
  required: boolean;
  unit: string | null;
  value: string | null;
  source_type: string | null;
  source_ref: string | null;
  confidence: number | null;
  updated_at: string | null;
  status: string | null;
  version: number | null;
  reason: string | null;
  evidence_ids: number[];
};

export type TimelineEntry = {
  event_type: string;
  description: string;
  actor: string;
  created_at: string;
  id: number;
  step_id: string | null;
  entry_hash: string;
};

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  const multipart = typeof FormData !== "undefined" && init?.body instanceof FormData;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        ...(multipart ? {} : { "Content-Type": "application/json" }),
        ...init?.headers,
      },
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the API running?", 0);
  }

  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("saarthi:auth-required"));
    }
    let message = `Request failed (${response.status})`;
    let code: string | undefined;
    try {
      const body = await response.json();
      const detail = body.detail;
      if (typeof detail === "string") message = detail;
      else if (detail?.message) {
        message = detail.message;
        code = detail.code;
      } else if (Array.isArray(detail) && detail[0]?.msg) message = detail[0].msg;
    } catch {
      // keep the default message
    }
    throw new ApiError(message, response.status, code);
  }

  return response.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined }),
  upload: <T>(path: string, body: FormData) =>
    request<T>(path, { method: "POST", body }),
  put: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
};

// What the worker sees when the server refuses something. Keyed by the server's error code.
const FRIENDLY_ERRORS: Record<string, string> = {
  step_locked: "This step is locked until the earlier step is done.",
  another_step_active: "Finish or pause the step you already started first.",
  illegal_transition: "That is not possible from the step's current state.",
  mandatory_step_cannot_skip: "This step is required and cannot be skipped.",
  reason_required: "Please type a reason (at least 3 letters).",
  mandatory_pending: "Some required steps are not finished yet.",
  session_closed: "This task was already submitted and can no longer be changed.",
  invalid_value: "That value is not valid for this field.",
    forbidden_role: "Reviewers can look but not change anything.",
};

export function friendlyError(error: unknown): string {
  if (error instanceof ApiError && error.code && FRIENDLY_ERRORS[error.code]) {
    return FRIENDLY_ERRORS[error.code];
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

// Step states: a symbol and a word, so meaning never depends on colour alone.
export const STEP_STATE: Record<string, { symbol: string; label: string }> = {
  pending: { symbol: "○", label: "To do" },
  active: { symbol: "▶", label: "In progress" },
  captured: { symbol: "✓", label: "Done" },
  needs_attention: { symbol: "!", label: "Needs attention" },
  escalated: { symbol: "⚑", label: "Escalated" },
  skipped_with_reason: { symbol: "⤼", label: "Skipped" },
};

export const EVIDENCE_LABELS: Record<string, string> = {
  photo: "Photo",
  voice: "Voice note",
  audio: "Voice note",
  number: "Number",
  text: "Typed note",
  document: "Document",
};

// Names the worker sees. The server sends these status words.
export const STATUS_LABELS: Record<string, string> = {
  created: "Not started",
  in_progress: "In progress",
  blocked: "Needs attention",
  ready_for_review: "Ready for review",
  submitted: "Submitted",
};

export const STATUS_FILTERS = ["all", ...Object.keys(STATUS_LABELS)] as const;
