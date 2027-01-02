"""Evidence and observations. No observation is saved without evidence."""

import hashlib
import json
import math

from sqlmodel import Session, select

from api.app.models import (
    Evidence,
    Observation,
    ObservationEvidence,
    TaskPack,
    TaskSession,
)
from api.app.schemas.evidence import EvidenceRead, NoteCreate, ObservationRead
from api.app.schemas.task_session import FieldRead, FieldSet
from api.app.services import conflicts, rule_runner
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log


def _load_session(session_id: int, db: Session) -> TaskSession:
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")
    return task_session


def _open_session(session_id: int, db: Session) -> TaskSession:
    task_session = _load_session(session_id, db)
    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )
    return task_session


def _definition(task_session: TaskSession, db: Session) -> dict:
    pack = db.get(TaskPack, task_session.task_pack_id)
    return json.loads(pack.definition_json)


def _find_field(definition: dict, field_id: str) -> dict:
    for field in definition.get("fields", []):
        if field["id"] == field_id:
            return field
    raise ValueError(f"Field '{field_id}' is not part of this task pack")


def _step_for_field(definition: dict, field_id: str) -> str | None:
    for step in definition["steps"]:
        if field_id in step.get("field_ids", []):
            return step["id"]
    return None


def _history_rows(session_id: int, field_id: str, db: Session) -> list[Observation]:
    """Every version of one field, newest first."""
    query = (
        select(Observation)
        .where(
            Observation.task_session_id == session_id,
            Observation.field_id == field_id,
        )
        .order_by(Observation.version.desc())
    )
    return list(db.exec(query).all())


def _evidence_ids(observation_id: int, db: Session) -> list[int]:
    query = select(ObservationEvidence.evidence_id).where(
        ObservationEvidence.observation_id == observation_id
    )
    return list(db.exec(query).all())


def check_not_replaced(evidence: Evidence) -> None:
    """A blurred photo's original has no file any more: work on the new one."""
    if evidence.type == "photo" and evidence.file_path is None:
        raise MoveError(409, "replaced", "This photo was replaced by a blurred copy")


def _add_evidence(
    db: Session, task_session: TaskSession, actor: str | None = None, **values
) -> Evidence:
    """Store one evidence row and record its fingerprint in the audit chain."""
    content = values.get("content")
    digest = values.pop("sha256", None)  # uploads pass the file's own hash
    if content:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    evidence = Evidence(task_session_id=task_session.id, sha256=digest, **values)
    db.add(evidence)
    db.flush()  # gives the row an id
    add_audit_log(
        db,
        task_session.id,
        "evidence_added",
        f"evidence {evidence.id} ({evidence.type}) sha256={evidence.sha256}",
        actor=actor or f"worker:{task_session.worker_id}",
        step_id=evidence.step_id,
    )
    return evidence


def _add_version(
    db: Session,
    task_session: TaskSession,
    definition: dict,
    field: dict,
    previous: Observation | None,
    content: str,
    **values,
) -> Observation:
    """Write the next version of a field together with its evidence."""
    old_evidence = _evidence_ids(previous.id, db) if previous else []
    evidence = _add_evidence(
        db,
        task_session,
        step_id=_step_for_field(definition, field["id"]),
        type="form",  # until Phase 3, everything arrives as a form submission
        capture_method="form",
        content=content,
        source_ref=values.get("source_ref"),
        supersedes_id=old_evidence[-1] if old_evidence else None,
    )

    if previous:
        previous.superseded = True
        db.add(previous)

    observation = Observation(
        task_session_id=task_session.id,
        field_id=field["id"],
        version=previous.version + 1 if previous else 1,
        unit=field.get("unit"),
        **values,
    )
    db.add(observation)
    db.flush()
    db.add(ObservationEvidence(observation_id=observation.id, evidence_id=evidence.id))
    return observation


def _field_read(field: dict, row: Observation | None, db: Session) -> FieldRead:
    result = FieldRead(
        field_id=field["id"],
        label=field["label"],
        label_hi=field.get("label_hi"),
        type=field["type"],
        required=field.get("required", True),
        unit=field.get("unit"),
    )
    if row:
        result.value = row.value
        result.source_type = row.source_type
        result.source_ref = row.source_ref
        result.confidence = row.confidence
        result.updated_at = row.created_at
        result.status = row.status
        result.version = row.version
        result.reason = row.reason
        result.evidence_ids = _evidence_ids(row.id, db)
    return result


def get_fields(session_id: int, db: Session) -> list[FieldRead]:
    task_session = _load_session(session_id, db)
    query = select(Observation).where(
        Observation.task_session_id == session_id,
        Observation.superseded == False,
    )
    current = {row.field_id: row for row in db.exec(query).all()}
    definition = _definition(task_session, db)
    fields = [
        _field_read(field, current.get(field["id"]), db)
        for field in definition.get("fields", [])
    ]
    differ = {
        item["field_id"] for item in conflicts.find(session_id, fields, definition, db)
    }
    for field in fields:
        if field.field_id in differ and field.status != "not_observed":
            field.status = "conflicting"
    return fields


def set_field(
    session_id: int,
    field_id: str,
    data: FieldSet,
    db: Session,
    audio_id: int | None = None,  # set only after the worker said yes to it
) -> FieldRead:
    """Record a value. A second value for the same field is a correction."""
    task_session = _open_session(session_id, db)
    definition = _definition(task_session, db)
    field = _find_field(definition, field_id)

    value = str(data.value).strip()
    if not value:
        raise MoveError(422, "invalid_value", "The value cannot be empty")

    if field["type"] == "number":
        try:
            number = float(value)
        except ValueError:
            number = math.nan
        if not math.isfinite(number):
            raise MoveError(
                422,
                "invalid_value",
                f"'{field['label']}' must be a number",
                {"field": field_id, "value": value},
            )

    history = _history_rows(session_id, field_id, db)
    previous = history[0] if history else None
    observation = _add_version(
        db,
        task_session,
        definition,
        field,
        previous,
        content=value,
        value=value,
        status=(
            "confirmed" if data.source_type == "manual" or audio_id else "unverified"
        ),
        source_type=data.source_type,
        source_ref=data.source_ref,
        confidence=data.confidence,
    )
    if audio_id:  # the recording backs the value too
        db.add(ObservationEvidence(observation_id=observation.id, evidence_id=audio_id))
    if previous and previous.value is not None:
        description = f"{field_id}: {previous.value} -> {value} ({data.source_type})"
    else:
        description = f"{field_id} = {value} ({data.source_type})"
    add_audit_log(
        db,
        session_id,
        "field_set",
        description,
        actor=f"worker:{task_session.worker_id}",
        step_id=_step_for_field(definition, field_id),
    )
    db.commit()
    rule_runner.rerun(session_id, {field_id}, db)
    return next(f for f in get_fields(session_id, db) if f.field_id == field_id)


def mark_not_observed(
    session_id: int, field_id: str, reason: str, db: Session
) -> FieldRead:
    task_session = _open_session(session_id, db)
    definition = _definition(task_session, db)
    field = _find_field(definition, field_id)

    reason = reason.strip()
    if len(reason) < 3:
        raise MoveError(
            422, "reason_required", "Please give a reason (at least 3 characters)."
        )

    history = _history_rows(session_id, field_id, db)
    # Read the old value first, so the audit entry can show what was replaced.
    before = history[0].value if history and history[0].value else "no value"

    _add_version(
        db,
        task_session,
        definition,
        field,
        history[0] if history else None,
        content=reason,
        value=None,
        status="not_observed",
        source_type="manual",
        reason=reason,
    )
    add_audit_log(
        db,
        session_id,
        "field_not_observed",
        f"{field_id}: {before} -> not observed ({reason})",
        actor=f"worker:{task_session.worker_id}",
        step_id=_step_for_field(definition, field_id),
    )
    db.commit()
    rule_runner.rerun(session_id, {field_id}, db)
    return next(f for f in get_fields(session_id, db) if f.field_id == field_id)


def get_history(session_id: int, field_id: str, db: Session) -> list[ObservationRead]:
    task_session = _load_session(session_id, db)
    _find_field(_definition(task_session, db), field_id)
    return [
        ObservationRead(**row.model_dump(), evidence_ids=_evidence_ids(row.id, db))
        for row in _history_rows(session_id, field_id, db)
    ]


def add_note(session_id: int, data: NoteCreate, db: Session) -> EvidenceRead:
    task_session = _open_session(session_id, db)
    content = data.content.strip()
    if not content:
        raise MoveError(422, "invalid_value", "The note cannot be empty")

    step_ids = {step["id"] for step in _definition(task_session, db)["steps"]}
    if data.step_id is not None and data.step_id not in step_ids:
        raise ValueError(f"Step '{data.step_id}' is not part of this session")

    evidence = _add_evidence(
        db,
        task_session,
        step_id=data.step_id,
        type="note",
        capture_method="typed",
        content=content,
    )
    db.commit()
    db.refresh(evidence)  # commit clears the object, so load it again
    return EvidenceRead(**evidence.model_dump())


def list_evidence(
    session_id: int, step_id: str | None, evidence_type: str | None, db: Session
) -> list[EvidenceRead]:
    _load_session(session_id, db)
    query = select(Evidence).where(Evidence.task_session_id == session_id)
    if step_id:
        query = query.where(Evidence.step_id == step_id)
    if evidence_type:
        query = query.where(Evidence.type == evidence_type)
    rows = db.exec(query.order_by(Evidence.id)).all()
    return [EvidenceRead(**row.model_dump()) for row in rows]


def get_evidence(evidence_id: int, db: Session) -> EvidenceRead:
    evidence = db.get(Evidence, evidence_id)
    if not evidence:
        raise ValueError("Evidence not found")
    return EvidenceRead(**evidence.model_dump())
