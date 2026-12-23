from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class TaskSession(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)

    worker_id: int = Field(foreign_key="worker.id")
    task_pack_id: int = Field(foreign_key="taskpack.id")

    status: str = "pending"

    started_at: datetime | None = None
    completed_at: datetime | None = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
