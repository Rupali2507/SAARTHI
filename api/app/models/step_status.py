from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class StepStatus(SQLModel, table=True):
    """The state of one checklist step inside one task session."""

    __table_args__ = (UniqueConstraint("task_session_id", "step_id"),)

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    step_id: str

    state: str = "pending"
    reason: str | None = None

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
