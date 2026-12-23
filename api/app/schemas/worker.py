from sqlmodel import SQLModel


class WorkerCreate(SQLModel):
    name: str
    phone: str
    role: str = "worker"


class WorkerRead(SQLModel):
    id: int
    name: str
    phone: str
    role: str
    is_active: bool


class WorkerUpdate(SQLModel):
    name: str | None = None
    phone: str | None = None
    role: str | None = None
    is_active: bool | None = None
