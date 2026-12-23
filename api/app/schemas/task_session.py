from datetime import datetime

from pydantic import BaseModel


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
