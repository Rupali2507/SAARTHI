from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class WorkerTaskPack(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    worker_id: int = Field(foreign_key="worker.id", index=True)
    task_pack_id: int = Field(foreign_key="taskpack.id", index=True)
    assigned_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
