from datetime import datetime

from pydantic import BaseModel
from sqlmodel import SQLModel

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


class StepStatusRead(SQLModel):
    step_id: str
    state: str
    mandatory: bool
    locked: bool
    locked_by: list[str]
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
