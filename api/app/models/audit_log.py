from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class AuditLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    task_session_id: int = Field(foreign_key="tasksession.id")
    event_type: str
    description: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    step_id: str | None = None
    # Who did it, and the hash chain (each entry points at the one before it).
    actor: str = Field(default="system", sa_column_kwargs={"server_default": "system"})
    prev_hash: str = Field(default="", sa_column_kwargs={"server_default": ""})
    entry_hash: str = Field(default="", sa_column_kwargs={"server_default": ""})
