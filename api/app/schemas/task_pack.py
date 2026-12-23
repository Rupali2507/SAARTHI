from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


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


class SuppliedAsset(BaseModel):
    id: str
    type: Literal["document", "photo", "audio"]
    file_path: str
    step_id: str | None = None
    description: str | None = None


class Terminology(BaseModel):
    term: str
    translations: dict[str, str] = Field(default_factory=dict)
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
    supplied_assets: list[SuppliedAsset] = Field(default_factory=list)
    terminology: list[Terminology] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_asset_steps(self):
        step_ids = {step.id for step in self.steps}

        for asset in self.supplied_assets:
            if asset.step_id and asset.step_id not in step_ids:
                raise ValueError(
                    f"Asset '{asset.id}' references unknown step '{asset.step_id}'"
                )

        return self
