from datetime import datetime
from typing import Literal

from sqlmodel import SQLModel


class NoteCreate(SQLModel):
    type: Literal["note"] = "note"
    step_id: str | None = None
    content: str


class NotObserved(SQLModel):
    reason: str


class EvidenceRead(SQLModel):
    id: int
    task_session_id: int
    step_id: str | None
    type: str
    content: str | None
    capture_method: str
    source_ref: str | None
    sha256: str | None
    supersedes_id: int | None
    created_at: datetime
    mime: str | None = None
    size_bytes: int | None = None


class ObservationRead(SQLModel):
    id: int
    task_session_id: int
    field_id: str
    version: int
    value: str | None
    unit: str | None
    status: str
    source_type: str
    source_ref: str | None
    confidence: float | None
    reason: str | None
    superseded: bool
    created_at: datetime
    evidence_ids: list[int]
