"""The worker decides on each candidate, and is asked about what is still empty."""

from sqlmodel import Session, select

from api.app.models import CandidateValue, Evidence
from api.app.schemas.task_session import FieldSet
from api.app.services import detectors, evidence_service, extraction_service, replies
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

# What kind of evidence a value came from, as the field records it.
SOURCE_TYPES = {"audio": "voice", "photo": "photo", "document": "document"}


def decide(
    session_id: int,
    candidate_id: int,
    action: str,
    value: str | None,
    db: Session,
    reason: str | None = None,
) -> dict:
    """accept, edit or reject. Only accept and edit change the field."""
    task_session = evidence_service._open_session(session_id, db)
    current = extraction_service.list_candidates(session_id, db)
    if not any(row["id"] == candidate_id for row in current):
        raise ValueError("Candidate not found")
    candidate = db.get(CandidateValue, candidate_id)
    if candidate.status != "pending":
        raise MoveError(
            409, "already_decided", f"This value was already {candidate.status}"
        )
    if action == "edit" and not (value or "").strip():
        raise MoveError(422, "invalid_value", "Type the correct value")
    reason = (reason or "").strip()
    recorded = next(
        (
            f
            for f in evidence_service.get_fields(session_id, db)
            if f.field_id == candidate.field_id and f.value is not None
        ),
        None,
    )
    # Settling two values that differ must say why.
    differs = recorded and not detectors.same_value(
        recorded.type, recorded.value, candidate.value
    )
    if differs and len(reason) < 3:
        raise MoveError(
            422, "reason_required", "Please give a reason (at least 3 characters)."
        )

    candidate.status = {"accept": "accepted", "edit": "edited", "reject": "rejected"}[
        action
    ]
    db.add(candidate)
    add_audit_log(
        db,
        session_id,
        f"candidate_{candidate.status}",
        f"candidate {candidate.id}: {candidate.field_id} = {candidate.value}"
        + (f" ({reason})" if reason else ""),
        actor=f"worker:{task_session.worker_id}",
    )

    field = None
    ref = f"candidate {candidate.id}"
    if action == "accept":
        evidence = db.get(Evidence, candidate.evidence_id)
        data = FieldSet(
            value=candidate.value,
            source_type=SOURCE_TYPES.get(evidence.type, "manual"),
            source_ref=ref,
            confidence=candidate.confidence,
        )
        # audio_id links the source evidence to the value and marks it confirmed.
        field = evidence_service.set_field(
            session_id, candidate.field_id, data, db, audio_id=evidence.id
        )
    elif action == "edit":  # the worker's own words: a new manual evidence row
        data = FieldSet(value=value, source_type="manual", source_ref=ref)
        field = evidence_service.set_field(session_id, candidate.field_id, data, db)
    else:
        db.commit()

    db.refresh(candidate)
    return {"candidate_id": candidate.id, "status": candidate.status, "field": field}


def gaps(session_id: int, lang: str, db: Session) -> list[dict]:
    """One targeted question for every required field that is still empty."""
    task_session = evidence_service._load_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    fields = {f["id"]: f for f in definition.get("fields", [])}
    query = select(CandidateValue.id).where(
        CandidateValue.task_session_id == session_id,
        CandidateValue.status == "pending",
    )
    pending = set(db.exec(query).all())
    waiting = {}
    for row in extraction_service.list_candidates(session_id, db):
        if row["id"] in pending:
            waiting.setdefault(row["field_id"], []).append(row["id"])

    replies.set_language(lang)
    result = []
    for field in evidence_service.get_fields(session_id, db):
        if not field.required or field.status is not None:
            continue  # "not observed" counts as answered
        label = field.label
        if replies.current_language() == "hi":
            label = fields[field.field_id].get("label_hi") or label
        ids = waiting.get(field.field_id, [])
        result.append(
            {
                "field_id": field.field_id,
                "step_id": evidence_service._step_for_field(definition, field.field_id),
                "candidate_ids": ids,
                "question": replies.say("gap_review" if ids else "gap", label=label),
            }
        )
    return result


def resolve(
    session_id: int, field_id: str, value: str, reason: str, db: Session
) -> dict:
    """Settle two differing values: keep one, reject the rest, record why."""
    task_session = evidence_service._open_session(session_id, db)
    reason = reason.strip()
    if len(reason) < 3:
        raise MoveError(
            422, "reason_required", "Please give a reason (at least 3 characters)."
        )
    field = next(
        (
            f
            for f in evidence_service.get_fields(session_id, db)
            if f.field_id == field_id
        ),
        None,
    )
    if not field:
        raise ValueError("Field not found")
    pending = [
        row
        for row in extraction_service.list_candidates(session_id, db)
        if row["field_id"] == field_id and row["status"] == "pending"
    ]
    keeps_record = field.value is not None and detectors.same_value(
        field.type, field.value, value
    )
    if not keeps_record:
        match = next(
            (r for r in pending if detectors.same_value(field.type, r["value"], value)),
            None,
        )
        if not match:
            raise MoveError(422, "invalid_value", "That value has no evidence")
        decide(session_id, match["id"], "accept", None, db, reason)
    for row in pending:
        candidate = db.get(CandidateValue, row["id"])
        if candidate.status == "pending":
            same = detectors.same_value(field.type, candidate.value, value)
            candidate.status = "accepted" if same else "rejected"
            db.add(candidate)
    add_audit_log(
        db,
        session_id,
        "contradiction_resolved",
        f"{field_id} = {value} ({reason})",
        actor=f"worker:{task_session.worker_id}",
    )
    db.commit()
    return {"field_id": field_id, "value": value}
