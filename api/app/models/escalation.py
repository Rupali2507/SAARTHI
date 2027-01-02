from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Escalation(SQLModel, table=True):
    """A question the copilot must not answer, kept for a human reviewer."""

    id: int | None = Field(default=None, primary_key=True)
    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    step_id: str | None = None
    question: str
    reason: str
    evidence_ids: str = "[]"  # JSON: what was recorded when the question was asked
    urgency: str = "routine"  # routine or urgent
    status: str = "open"  # open, answered or closed
    response: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    answered_at: datetime | None = None
