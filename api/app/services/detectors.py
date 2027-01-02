"""Find evidence that disagrees, and evidence that is still missing.

Plain Python only. It reports both sides and never picks a winner.
"""

import json
import re
from datetime import datetime

# Which source to suggest first: confirmed typed values, then text read clearly from a
# picture, then what was heard, then unclear picture text, then the model.
TYPED, CLEAR_OCR, HEARD, UNCLEAR_OCR, MODEL = range(5)
HIGH_CONFIDENCE = 0.8
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %B %Y", "%d %b %Y")
WATCHED = ("leak", "crack", "damage", "rust", "smoke")


def suggest(sides: list[dict], types: dict) -> None:
    """Mark the side with the most trusted source. A person still decides."""

    def rank(side: dict) -> int:
        if side["sources"] == ["llm"]:
            return MODEL
        if "manual" in side["sources"]:
            return TYPED
        kinds = {types.get(i) for i in side["evidence_ids"]}
        if kinds & {"photo", "document"}:
            sure = (side.get("confidence") or 0) >= HIGH_CONFIDENCE
            return CLEAR_OCR if sure else UNCLEAR_OCR
        if "audio" in kinds:
            return HEARD
        return TYPED if kinds & {"form", "note"} else MODEL

    best = min(sides, key=rank, default=None)
    for side in sides:
        side["suggested"] = side is best


def denials(evidence: list) -> list[dict]:
    """A worker says "no leak" and a photo description of that step shows one."""
    found = []
    for word in WATCHED:
        no = rf"\bno (?:\w+ )?{word}|\b{word}\w* (?:nahi|नहीं)"
        said, seen = {}, {}
        for row in evidence:
            if row.description:
                data = json.loads(row.description)
                text = " ".join([data.get("description", ""), *data.get("objects", [])])
                if re.search(rf"\b{word}", text, re.IGNORECASE) and not re.search(
                    no, text, re.IGNORECASE
                ):
                    seen[row.step_id] = {"evidence_id": row.id, "text": text}
                continue
            heard = json.loads(row.transcript).get("text", "") if row.transcript else ""
            text = heard or row.content or ""
            if re.search(no, text, re.IGNORECASE):
                said[row.step_id] = {"evidence_id": row.id, "text": text}
        for step_id in said.keys() & seen.keys():
            found.append(
                {
                    "step_id": step_id,
                    "word": word,
                    "said": said[step_id],
                    "seen": seen[step_id],
                }
            )
    return found


def unsupported_steps(
    steps: list, evidence: list, fields: list, field_ids: dict
) -> list:
    """Steps marked done that nothing backs up."""
    with_files = {row.step_id for row in evidence if row.capture_method != "pack"}
    backed = {f.field_id for f in fields if f.evidence_ids}
    return [
        {
            "kind": "no_evidence",
            "id": s.step_id,
            "detail": "Marked done with no evidence",
        }
        for s in steps
        if s.state == "captured"
        and s.step_id not in with_files
        and not backed & set(field_ids.get(s.step_id, []))
    ]


def _same(field_type: str, value: str):
    """A form of the value that is safe to compare: 230 and 230.0 are equal."""
    text = str(value).strip().casefold()
    if field_type == "number":
        try:
            return float(text)
        except ValueError:
            return text
    if field_type == "date":  # 12/03/2026 and 2026-03-12 are the same day
        for form in DATE_FORMATS:
            try:
                return datetime.strptime(text, form).date().isoformat()
            except ValueError:
                continue
    return text


def same_value(field_type: str, first: str, second: str) -> bool:
    return _same(field_type, first) == _same(field_type, second)


def _add_side(
    sides: dict,
    field_type: str,
    value,
    evidence_ids: list,
    source: str,
    confidence: float | None = None,
):
    """Group equal values together, keeping every source of each."""
    side = sides.setdefault(
        _same(field_type, value),
        {"value": value, "evidence_ids": [], "sources": []},
    )
    side["evidence_ids"] += [i for i in evidence_ids if i not in side["evidence_ids"]]
    if source not in side["sources"]:
        side["sources"].append(source)
    if confidence is not None:
        side["confidence"] = max(confidence, side.get("confidence") or 0)


def unreadable(evidence: list, field_ids: dict) -> list[dict]:
    """Rejected files and weakly read text. `field_ids` maps step id to its fields."""
    accepted = {}  # step id -> newest accepted evidence id
    for row in evidence:
        if row.quality and json.loads(row.quality).get("passed"):
            accepted[row.step_id] = row.id
    found = []
    for row in evidence:
        if row.capture_method == "pack":
            continue
        quality = json.loads(row.quality) if row.quality else {}
        reason = None
        if quality.get("passed") is False:
            reason = quality.get("message") or "Failed the quality check"
        elif row.ocr:
            pages = json.loads(row.ocr).get("pages", [])
            weak = sum(not line["readable"] for p in pages for line in p["lines"])
            reason = f"{weak} line(s) of text could not be read" if weak else None
        if reason:
            found.append(
                {
                    "evidence_id": row.id,
                    "step_id": row.step_id,
                    "field_ids": field_ids.get(row.step_id, []),
                    "reason": reason,
                    "retaken": accepted.get(row.step_id, 0) > row.id,
                }
            )
    return found


def contradictions(
    fields: list,
    candidates: list[dict],
    tolerances: dict | None = None,
    readings: dict | None = None,  # field id -> earlier values nobody has settled
) -> list[dict]:
    """Fields whose readings and undecided findings do not all agree."""
    found = []
    for field in fields:
        sides: dict = {}
        if field.value is not None:
            _add_side(
                sides, field.type, field.value, field.evidence_ids, field.source_type
            )
        for earlier in (readings or {}).get(field.field_id, []):
            _add_side(
                sides,
                field.type,
                earlier["value"],
                earlier["evidence_ids"],
                earlier["source"],
            )
        for item in candidates:
            if item["field_id"] == field.field_id and item["status"] == "pending":
                _add_side(
                    sides,
                    field.type,
                    item["value"],
                    [item["evidence_id"]],
                    item["extractor"],
                    item.get("confidence"),
                )

        # Numbers closer than the pack's tolerance agree.
        allowed = (tolerances or {}).get(field.field_id)
        numeric = sides and all(isinstance(key, float) for key in sides)
        if allowed and numeric and max(sides) - min(sides) <= allowed:
            sides = dict(list(sides.items())[:1])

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
        if field.status == "unverified":
            detail = f"{field.label}: not confirmed"
            items.append(
                {"kind": "unconfirmed", "id": field.field_id, "detail": detail}
            )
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
