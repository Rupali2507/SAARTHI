from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class CandidateValue(SQLModel, table=True):
    """A value found in one piece of evidence. Proposed only, never chosen here."""

    id: int | None = Field(default=None, primary_key=True)
    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    field_id: str
    value: str
    unit: str | None = None
    evidence_id: int = Field(foreign_key="evidence.id", index=True)
    quote: str  # the exact words in the source
    locator: str  # JSON: characters, and a time span or a box when known
    extractor: str  # rule, manual, region or llm
    confidence: float | None = None
    status: str = "pending"  # pending, accepted, edited or rejected
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
