from datetime import UTC, datetime

from sqlalchemy import Text
from sqlmodel import Field, SQLModel


class TaskPack(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)

    pack_id: str = Field(index=True)
    version: int
    title: str

    definition_json: str = Field(default="{}", sa_type=Text)

    is_active: bool = True

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
