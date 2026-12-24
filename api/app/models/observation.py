from datetime import UTC, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Observation(SQLModel, table=True):
    """One version of one field's value. Old versions are kept as history."""

    __table_args__ = (UniqueConstraint("task_session_id", "field_id", "version"),)

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    field_id: str
    version: int = 1

    value: str | None = None  # None only when status is not_observed
    unit: str | None = None
    status: str  # confirmed, unverified or not_observed
    source_type: str  # manual, voice, photo or document
    source_ref: str | None = None
    confidence: float | None = None
    reason: str | None = None
    superseded: bool = False  # True once a newer version exists

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ObservationEvidence(SQLModel, table=True):
    """Which evidence rows back which observation."""

    observation_id: int = Field(foreign_key="observation.id", primary_key=True)
    evidence_id: int = Field(foreign_key="evidence.id", primary_key=True)
