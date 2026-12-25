from datetime import UTC, datetime

from sqlalchemy import Text
from sqlmodel import Field, SQLModel


class Message(SQLModel, table=True):
    """One chat message, from the worker or the copilot."""

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    step_id: str | None = None
    sender: str  # worker or copilot
    text: str = Field(sa_type=Text)
    lang: str = "en"
    intent: str | None = None  # only set on worker messages
    pending: str | None = None  # JSON: a value waiting for yes or no
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
