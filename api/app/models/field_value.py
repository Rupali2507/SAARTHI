from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class FieldValue(SQLModel, table=True):
    """One recorded value for one pack field in one task session, with its source."""

    __table_args__ = (UniqueConstraint("task_session_id", "field_id"),)

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    field_id: str

    value: str
    source_type: str  # manual, voice, photo or document
    source_ref: str | None = None  # later: which recording or photo it came from
    confidence: float | None = None

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
