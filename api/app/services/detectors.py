"""Find evidence that disagrees, and evidence that is still missing.

Plain Python only. It reports both sides and never picks a winner.
"""


def _same(field_type: str, value: str):
    """A form of the value that is safe to compare: 230 and 230.0 are equal."""
    text = str(value).strip().casefold()
    if field_type == "number":
        try:
            return float(text)
        except ValueError:
            return text
    return text


def same_value(field_type: str, first: str, second: str) -> bool:
    return _same(field_type, first) == _same(field_type, second)


def _add_side(sides: dict, field_type: str, value, evidence_ids: list, source: str):
    """Group equal values together, keeping every source of each."""
    side = sides.setdefault(
        _same(field_type, value),
        {"value": value, "evidence_ids": [], "sources": []},
    )
    side["evidence_ids"] += [i for i in evidence_ids if i not in side["evidence_ids"]]
    if source not in side["sources"]:
        side["sources"].append(source)


def contradictions(fields: list, candidates: list[dict]) -> list[dict]:
    """Fields whose recorded value and undecided findings do not all agree."""
    found = []
    for field in fields:
        sides: dict = {}
        if field.value is not None:
            _add_side(
                sides, field.type, field.value, field.evidence_ids, field.source_type
            )
        for item in candidates:
            if item["field_id"] == field.field_id and item["status"] == "pending":
                _add_side(
                    sides,
                    field.type,
                    item["value"],
                    [item["evidence_id"]],
                    item["extractor"],
                )

        # "Not observed" together with a finding is also a disagreement.
        not_observed = field.status == "not_observed" and bool(sides)
        if len(sides) > 1 or not_observed:
            found.append(
                {
                    "field_id": field.field_id,
                    "label": field.label,
                    "not_observed": not_observed,
                    "sides": list(sides.values()),
                }
            )
    return found


def missing(fields: list, steps: list) -> list[dict]:
    """Everything still open, most important first."""
    items = []
    for field in fields:
        if field.required and field.status is None:
            items.append({"kind": "field", "id": field.field_id, "detail": field.label})
    for step in steps:
        if step.state == "skipped_with_reason":
            continue
        for photo in step.photos:
            if not photo.met:
                detail = f"{photo.subject} ({photo.have} of {photo.need})"
                items.append({"kind": "photo", "id": step.step_id, "detail": detail})
            elif photo.waived:
                detail = f"{photo.subject}: could not be captured"
                items.append({"kind": "waived", "id": step.step_id, "detail": detail})
    for field in fields:
        if field.status == "not_observed":
            detail = f"{field.label}: {field.reason}"
            items.append(
                {"kind": "not_observed", "id": field.field_id, "detail": detail}
            )
    for step in steps:
        if step.state == "skipped_with_reason":
            items.append(
                {"kind": "skipped_step", "id": step.step_id, "detail": step.reason}
            )
    return items
