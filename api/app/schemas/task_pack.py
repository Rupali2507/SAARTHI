from typing import Any

from pydantic import BaseModel, Field


class TaskStep(BaseModel):
    id: str
    instruction: str
    required_evidence_types: list[str] = Field(default_factory=list)


class TaskField(BaseModel):
    id: str
    label: str
    type: str
    required: bool = True
    unit: str | None = None


class TaskPackSchema(BaseModel):
    pack_id: str
    version: int = Field(gt=0)
    title: str

    steps: list[TaskStep]
    fields: list[TaskField]

    validation_rules: list[dict[str, Any]] = Field(default_factory=list)
    calculations: list[dict[str, Any]] = Field(default_factory=list)
    escalation_triggers: list[dict[str, Any]] = Field(default_factory=list)
