from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlmodel import Field, SQLModel

from api.app.services.step_rules import StepState


class TaskSessionCreate(BaseModel):
    worker_id: int
    pack_id: str
    version: int


class TaskSessionRead(BaseModel):
    id: int
    worker_id: int
    task_pack_id: int
    status: str
    started_at: datetime | None
    completed_at: datetime | None


class StepMove(SQLModel):
    """What the app sends to move a step to a new state."""

    state: StepState
    reason: str | None = None


class PhotoProgress(SQLModel):
    """How far a step is towards the photos it asks for."""

    subject: str
    hint: str | None = None
    hint_hi: str | None = None
    need: int
    have: int
    waived: bool  # the worker said it could not be captured, and why
    met: bool


class StepStatusRead(SQLModel):
    step_id: str
    instruction: str = ""
    instruction_hi: str | None = None
    required_evidence_types: list[str] = []
    state: str
    mandatory: bool
    locked: bool
    locked_by: list[str]
    field_ids: list[str] = []
    photos: list[PhotoProgress] = []
    reason: str | None = None
    updated_at: datetime


class ProgressRead(SQLModel):
    captured: int
    total: int
    mandatory_pending: int


class TaskSessionDetail(TaskSessionRead):
    current_step_id: str | None
    progress: ProgressRead
    steps: list[StepStatusRead]


class FieldSet(SQLModel):
    """What the app sends to record a value. A source is always required."""

    value: str | int | float
    source_type: Literal["manual", "voice", "photo", "document"]
    source_ref: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class FieldRead(SQLModel):
    label_hi: str | None = None
    field_id: str
    label: str
    type: str
    required: bool
    unit: str | None = None
    value: str | None = None
    source_type: str | None = None
    source_ref: str | None = None
    confidence: float | None = None
    updated_at: datetime | None = None
    status: str | None = None
    version: int | None = None
    reason: str | None = None
    evidence_ids: list[int] = []
