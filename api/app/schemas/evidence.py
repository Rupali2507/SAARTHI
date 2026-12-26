import json
from datetime import datetime
from typing import Literal

from pydantic import field_validator
from sqlmodel import SQLModel


class NoteCreate(SQLModel):
    type: Literal["note"] = "note"
    step_id: str | None = None
    content: str


class NotObserved(SQLModel):
    reason: str


class PhotoException(SQLModel):
    """The worker could not take a required photo. The reason is kept in the record."""

    reason: str
    subject: str | None = (
        None  # needed only when the step asks for more than one kind of photo
    )


class TranscribeRequest(SQLModel):
    evidence_id: int
    lang: Literal["en", "hi", "auto"] = "auto"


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
    transcript: dict | None = None
    quality: dict | None = None
    subject: str | None = None
    ocr: dict | None = None
    description: dict | None = None

    @field_validator("transcript", "quality", "ocr", "description", mode="before")
    @classmethod
    def read_json(cls, value):
        """The database keeps these as JSON text."""
        return json.loads(value) if isinstance(value, str) else value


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
