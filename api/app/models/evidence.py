from datetime import UTC, datetime

from sqlalchemy import Text
from sqlmodel import Field, SQLModel


class Evidence(SQLModel, table=True):
    """One captured item. Rows are never edited: a correction adds a new row."""

    id: int | None = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id", index=True)
    step_id: str | None = None

    type: str  # note, form, photo, audio or document
    content: str | None = Field(default=None, sa_type=Text)  # None for files
    capture_method: str  # typed, form, microphone, camera, gallery, file or pack
    source_ref: str | None = None
    sha256: str | None = None  # fingerprint of the content
    supersedes_id: int | None = Field(default=None, foreign_key="evidence.id")
    file_path: str | None = None
    mime: str | None = None
    size_bytes: int | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    transcript: str | None = Field(default=None, sa_type=Text)  # JSON text
    quality: str | None = Field(default=None, sa_type=Text)  # JSON text, photos
    subject: str | None = None  # which photo requirement of the step this answers
    ocr: str | None = Field(default=None, sa_type=Text)  # JSON text: lines and boxes
    description: str | None = Field(default=None, sa_type=Text)  # JSON text
