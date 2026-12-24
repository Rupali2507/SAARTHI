from datetime import datetime
from typing import Literal

from sqlmodel import SQLModel

from api.app.schemas.evidence import ObservationRead
from api.app.schemas.task_session import TaskSessionDetail


class MessageSend(SQLModel):
    text: str
    step_id: str | None = None
    lang: Literal["en", "hi", "auto"] = "auto"


class MessageRead(SQLModel):
    id: int
    sender: str
    text: str
    lang: str
    step_id: str | None
    intent: str | None
    created_at: datetime


class ChatReply(SQLModel):
    worker_message: MessageRead
    copilot_message: MessageRead
    intent: dict
    observations: list[ObservationRead]
    session: TaskSessionDetail
