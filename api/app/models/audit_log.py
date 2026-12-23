from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


class AuditLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    task_session_id: int = Field(foreign_key="tasksession.id")

    event_type: str
    description: str

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )