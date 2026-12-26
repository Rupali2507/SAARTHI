"""Gather candidate values from a session's evidence, each with where it came from."""

import json

from sqlmodel import Session, select

from api.app.models import (
    CandidateValue,
    Evidence,
    Observation,
    ObservationEvidence,
    Region,
)
from api.app.services import (
    evidence_service,
    extractors,
    llm_extractor,
    region_service,
)
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log


def _usable(session_id: int, db: Session) -> list[Evidence]:
    """The worker's current evidence. Pack files are reference, not observations."""
    query = select(Evidence).where(Evidence.task_session_id == session_id)
    rows = db.exec(query.order_by(Evidence.id)).all()
    replaced = {row.supersedes_id for row in rows}
    return [r for r in rows if r.id not in replaced and r.capture_method != "pack"]


def _lines(evidence: Evidence):
    """(source text, extra locator, confidence, word timings) for all readable text."""
    if evidence.transcript:
        heard = json.loads(evidence.transcript)
        if heard.get("quality", {}).get("passed"):
            yield heard["text"], {}, None, heard.get("words") or []
    if evidence.ocr:
        for page in json.loads(evidence.ocr)["pages"]:
            for line in page["lines"]:
                if line["readable"]:
                    where = {"page": page["page"], "box": line["box"]}
                    yield line["text"], where, line["confidence"], []
    if evidence.description:
        # A vision model wrote this, so the locator says so.
        seen = json.loads(evidence.description)
        for text in [seen.get("description"), *seen.get("visible_text", [])]:
            if text:
                yield text, {"from": "photo_description"}, None, []
    if evidence.type == "note" and evidence.content:
        yield evidence.content, {}, None, []


def _place(locator: dict) -> list:
    """What tells two findings of the same value in one piece of evidence apart."""
    return [locator.get(key) for key in ("from", "page", "box", "region_id")]


def save_candidate(
    db: Session,
    field: dict,
    evidence: Evidence,
    value: str,
    quote: str,
    source: str,
    extractor: str,
    where: dict | None = None,
    confidence: float | None = None,
) -> CandidateValue:
    """The only way a candidate is stored. No support in the source, no row."""
    if not extractors.supported(field, value, quote, source):
        raise MoveError(422, "unsupported_value", "The source does not say this value")
    start = extractors.locate(quote, source, field.get("unit"))
    locator = {"start": start, "end": start + len(quote)} | (where or {})
    same = select(CandidateValue).where(
        CandidateValue.evidence_id == evidence.id,
        CandidateValue.field_id == field["id"],
        CandidateValue.value == value,
    )
    for row in db.exec(same).all():
        if _place(json.loads(row.locator)) == _place(locator):
            if row.quote == quote:  # word timings may be more exact now
                row.locator = json.dumps(locator, sort_keys=True)
                db.add(row)
            return row
    row = CandidateValue(
        task_session_id=evidence.task_session_id,
        field_id=field["id"],
        value=value,
        unit=field.get("unit"),
        evidence_id=evidence.id,
        quote=quote,
        locator=json.dumps(locator, sort_keys=True),
        extractor=extractor,
        confidence=confidence,
    )
    db.add(row)
    db.flush()
    return row


def _store(db, field, evidence, value, quote, line, extractor) -> None:
    """Save a finding from one line of text, adding the seconds for speech."""
    source, where, confidence, words = line
    if words:
        start = extractors.locate(quote, source, field.get("unit"))
        where = where | extractors.spoken_at(
            field, value, source, words, start, start + len(quote)
        )
    save_candidate(
        db, field, evidence, value, quote, source, extractor, where, confidence
    )


def _from_text(session_id: int, db: Session, definition: dict, fields: dict) -> None:
    """Rules on every line first; then the model, for what they did not find."""
    lines = [(e, line) for e in _usable(session_id, db) for line in _lines(e)]
    by_rule = set()
    for index, (evidence, line) in enumerate(lines):
        source = line[0]
        for field in fields.values():
            value = extractors.find(field, definition, source)
            if value and extractors.supported(field, value, source, source):
                _store(db, field, evidence, value, source, line, "rule")
                by_rule.add((index, field["id"]))

    texts = [line[0] for _, line in lines]
    for item in llm_extractor.propose(texts, list(fields.values()), session_id, db):
        evidence, line = lines[item["source"]]
        field = fields.get(item["field_id"])
        if not field or (item["source"], field["id"]) in by_rule:
            continue
        value, quote = item["value"].strip(), item["quote"]
        # The guard: an unsupported proposal is dropped, never repaired.
        if extractors.supported(field, value, quote, line[0]):
            _store(db, field, evidence, value, quote, line, "llm")


def _from_regions(session_id: int, db: Session, definition: dict, fields: dict) -> None:
    """A box the worker marked for a field: read only the readable lines inside it."""
    for evidence in _usable(session_id, db):
        query = select(Region).where(Region.evidence_id == evidence.id)
        for region in db.exec(query.order_by(Region.id)).all():
            field = fields.get(region.field_id)
            if not field:
                continue
            lines = [
                line
                for line in region_service.lines_inside(evidence, region)
                if line["readable"]
            ]
            text = " ".join(line["text"] for line in lines)
            value = extractors.from_box(field, definition, text) if lines else None
            if value and extractors.supported(field, value, text, text):
                where = {
                    "page": region.page,
                    "box": [region.left, region.top, region.width, region.height],
                    "region_id": region.id,
                }
                confidence = min(line["confidence"] for line in lines)
                save_candidate(
                    db,
                    field,
                    evidence,
                    value,
                    text,
                    text,
                    "region",
                    where,
                    confidence,
                )


def _typed(session_id: int, db: Session, fields: dict) -> None:
    """Values the worker typed are candidates too, backed by their form entry."""
    query = (
        select(Observation, Evidence)
        .join(ObservationEvidence, ObservationEvidence.observation_id == Observation.id)
        .join(Evidence, Evidence.id == ObservationEvidence.evidence_id)
        .where(
            Observation.task_session_id == session_id,
            Observation.superseded == False,
            Observation.source_type == "manual",
            Evidence.type == "form",
        )
    )
    for seen, evidence in db.exec(query).all():
        if seen.value and seen.field_id in fields and seen.value in evidence.content:
            save_candidate(
                db,
                fields[seen.field_id],
                evidence,
                evidence.content,
                evidence.content,
                evidence.content,
                "manual",
                confidence=1.0,
            )


def extract(session_id: int, db: Session) -> list[dict]:
    task_session = evidence_service._open_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    fields = {f["id"]: f for f in definition.get("fields", [])}
    _from_regions(session_id, db, definition, fields)
    _from_text(session_id, db, definition, fields)
    _typed(session_id, db, fields)
    result = list_candidates(session_id, db)
    add_audit_log(
        db,
        session_id,
        "values_extracted",
        f"{len(result)} candidate(s)",
        actor="system",
    )
    db.commit()
    return result


def list_candidates(session_id: int, db: Session) -> list[dict]:
    evidence_service._load_session(session_id, db)
    current = {row.id for row in _usable(session_id, db)}
    query = select(CandidateValue).where(CandidateValue.task_session_id == session_id)
    return [
        row.model_dump() | {"locator": json.loads(row.locator)}
        for row in db.exec(query.order_by(CandidateValue.id)).all()
        if row.evidence_id in current
    ]
