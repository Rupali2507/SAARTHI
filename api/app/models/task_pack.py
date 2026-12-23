from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Text
from sqlmodel import SQLModel, Field


class TaskPack(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    pack_id: str = Field(index=True)
    version: int
    title: str

    definition_json: str = Field(default="{}", sa_type=Text)

    is_active: bool = True

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )