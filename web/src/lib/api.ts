// Talks to the FastAPI backend. Every screen goes through this one file.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Worker = {
  id: number;
  name: string;
  phone: string;
  role: string;
  is_active: boolean;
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

export type StepStatus = {
  step_id: string;
  state: string;
  mandatory: boolean;
  locked: boolean;
  locked_by: string[];
  reason: string | null;
  updated_at: string;
};

export type TaskSessionDetail = TaskSessionSummary & {
  current_step_id: string | null;
  progress: { captured: number; total: number; mandatory_pending: number };
  steps: StepStatus[];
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
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the API running?", 0);
  }

  if (!response.ok) {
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