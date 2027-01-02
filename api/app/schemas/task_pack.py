from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class PhotoRequirement(BaseModel):
    """A photo a step needs, for example 2 photos of the equipment nameplate."""

    subject: str
    count: int = Field(default=1, ge=1, le=10)
    hint: str | None = (
        None  # shown over the camera, for example "Frame the gauge fully"
    )
    hint_hi: str | None = None


class TaskStep(BaseModel):
    id: str
    instruction: str
    required_evidence_types: list[str] = Field(default_factory=list)
    mandatory: bool = True  # mandatory steps cannot be skipped
    after: list[str] = Field(default_factory=list)  # step ids that must be done first
    field_ids: list[str] = Field(default_factory=list)
    instruction_hi: str | None = None
    photo_requirements: list[PhotoRequirement] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_photo_subjects(self):
        subjects = [item.subject for item in self.photo_requirements]
        if len(subjects) != len(set(subjects)):
            raise ValueError(f"Step '{self.id}' lists the same photo subject twice")
        return self


class TaskField(BaseModel):
    id: str
    label: str
    type: str
    required: bool = True
    unit: str | None = None
    label_hi: str | None = None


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


class OutOfScopeTopic(BaseModel):
    """A subject the copilot passes to a reviewer instead of discussing."""

    id: str
    label: str
    keywords: list[str] = Field(min_length=1)


RULE_OPERATORS = {
    "required",
    "requires_photo",
    "equals",
    "one_of",
    "between",
    "less_than",
    "greater_than",
    "at_most",
    "at_least",
    "regex",
    "cross_field",
    "date_order",
}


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
    out_of_scope_topics: list[OutOfScopeTopic] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_rule_references(self):
        """A typo in a rule would otherwise only show up later as "cannot check"."""
        known = {field.id for field in self.fields}
        for rule in self.validation_rules:
            name = rule.get("id")
            if not name:
                raise ValueError("Every validation rule needs an id")
            if rule.get("operator") not in RULE_OPERATORS:
                raise ValueError(
                    f"Rule '{name}' has unknown operator '{rule.get('operator')}'"
                )
            used = [rule.get("field")]
            if rule.get("operator") in ("cross_field", "date_order"):
                used.append(rule.get("other"))
            for field_id in used:
                if field_id not in known:
                    raise ValueError(f"Rule '{name}' uses unknown field '{field_id}'")
        for item in self.calculations:
            for field_id in item.get("inputs", {}).values():
                if field_id not in known:
                    raise ValueError(
                        f"Calculation '{item.get('id')}' uses unknown field "
                        f"'{field_id}'"
                    )
        return self

    @model_validator(mode="after")
    def validate_asset_steps(self):
        step_ids = {step.id for step in self.steps}

        for asset in self.supplied_assets:
            if asset.step_id and asset.step_id not in step_ids:
                raise ValueError(
                    f"Asset '{asset.id}' references unknown step '{asset.step_id}'"
                )

        return self

    @model_validator(mode="after")
    def validate_step_dependencies(self):
        step_ids = [step.id for step in self.steps]

        # Every step id must be unique.
        if len(step_ids) != len(set(step_ids)):
            raise ValueError("Step ids must be unique")

        # "after" may only point to steps that exist.
        for step in self.steps:
            for earlier in step.after:
                if earlier not in step_ids:
                    raise ValueError(
                        f"Step '{step.id}' comes after unknown step '{earlier}'"
                    )

        # No circular dependencies. Keep removing steps whose "after" steps are
        # already removed; if we get stuck, the steps left over depend on each other.
        remaining = {step.id: set(step.after) for step in self.steps}
        while remaining:
            ready = [
                step_id
                for step_id, waiting_for in remaining.items()
                if not (waiting_for & remaining.keys())
            ]
            if not ready:
                raise ValueError(
                    "Steps depend on each other in a circle: "
                    + ", ".join(sorted(remaining))
                )
            for step_id in ready:
                del remaining[step_id]

        return self

    @model_validator(mode="after")
    def validate_step_fields(self):
        field_ids = [field.id for field in self.fields]
        if len(field_ids) != len(set(field_ids)):
            raise ValueError("Field ids must be unique")

        used: set[str] = set()
        for step in self.steps:
            for field_id in step.field_ids:
                if field_id not in field_ids:
                    raise ValueError(
                        f"Step '{step.id}' collects unknown field '{field_id}'"
                    )
                if field_id in used:
                    raise ValueError(f"Field '{field_id}' is listed more than once")
                used.add(field_id)

        for field in self.fields:
            if field.required and field.id not in used:
                raise ValueError(f"Required field '{field.id}' is not in any step")

        return self
