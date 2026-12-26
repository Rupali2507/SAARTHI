from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Region(SQLModel, table=True):
    """A box the worker drew to say "the reading is here". Never edited."""

    id: int | None = Field(default=None, primary_key=True)

    evidence_id: int = Field(foreign_key="evidence.id", index=True)
    field_id: str | None = None  # which field the box is about, if the worker said
    page: int = 1
    # Shares of the picture, 0 to 1, so the box fits any copy of it.
    left: float
    top: float
    width: float
    height: float

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
