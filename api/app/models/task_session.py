from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


class TaskSession(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    worker_id: int = Field(foreign_key="worker.id")
    task_pack_id: int = Field(foreign_key="taskpack.id")

    status: str = "pending"

    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )