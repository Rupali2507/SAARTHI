from sqlmodel import Field, SQLModel


class Worker(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    phone: str = Field(index=True)
    role: str = "worker"
    is_active: bool = True
    password_hash: str | None = None
    is_demo: bool = False
