from datetime import datetime

from sqlmodel import Field, SQLModel


class Box(SQLModel):
    """A rectangle as shares of the picture, 0 to 1."""

    left: float = Field(ge=0, le=1)
    top: float = Field(ge=0, le=1)
    width: float = Field(ge=0.01, le=1)
    height: float = Field(ge=0.01, le=1)


class BlurRequest(SQLModel):
    boxes: list[Box] = Field(min_length=1, max_length=10)


class RegionCreate(Box):
    field_id: str | None = None
    page: int = Field(default=1, ge=1)


class RegionRead(RegionCreate):
    id: int
    evidence_id: int
    created_at: datetime
    ocr_text: str = ""  # what OCR read inside the box, if it has run
