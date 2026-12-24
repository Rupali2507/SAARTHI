from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class CallMetric(SQLModel, table=True):
    """One timed call: an API request now, a speech, OCR or LLM call in later phases."""

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int | None = Field(default=None, index=True)
    kind: str = Field(index=True)  # api, speech, ocr, llm
    name: str  # the route ("POST /task-sessions/{session_id}/submit") or the model name

    duration_ms: float
    input_size: int = 0  # bytes (request body, audio file, image ...)
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: float = 0.0
    status_code: int | None = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
