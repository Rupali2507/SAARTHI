"""Gather what disagrees in one session: readings, findings and descriptions.

A reading stops counting once the worker settles it: by saying it was wrong, by deciding
on a finding with a reason, or by resolving the conflict.
"""

from sqlmodel import Session, select

from api.app.models import (
    AuditLog,
    CandidateValue,
    Evidence,
    Observation,
    ObservationEvidence,
)
from api.app.services import detectors

# An observation whose source_ref starts like this replaces earlier readings on purpose.
SETTLES = ("correction", "candidate ", "resolved")
OBSERVATION_RESOLVED = "observation_resolved"


def current_evidence(session_id: int, db: Session) -> list[Evidence]:
    query = select(Evidence).where(Evidence.task_session_id == session_id)
    rows = db.exec(query.order_by(Evidence.id)).all()
    replaced = {row.supersedes_id for row in rows if row.type != "form"}
    return [r for r in rows if r.id not in replaced]


def _readings(session_id: int, db: Session) -> dict[str, list[dict]]:
    """Earlier values of each field that nobody has settled yet."""
    query = (
        select(Observation)
        .where(Observation.task_session_id == session_id)
        .order_by(Observation.version)
    )
    history: dict[str, list[Observation]] = {}
    for row in db.exec(query).all():
        history.setdefault(row.field_id, []).append(row)

    found = {}
    for field_id, versions in history.items():
        open_rows: list[Observation] = []
        for row in versions:
            if (row.source_ref or "").startswith(SETTLES):
                open_rows = []
            open_rows.append(row)
        earlier = []
        for row in open_rows[:-1]:  # the last one is the current value
            if row.value is None:
                continue
            query = select(ObservationEvidence.evidence_id).where(
                ObservationEvidence.observation_id == row.id
            )
            earlier.append(
                {
                    "value": row.value,
                    "source": row.source_type,
                    "evidence_ids": list(db.exec(query).all()),
                }
            )
        found[field_id] = earlier
    return found


def find(session_id: int, fields: list, definition: dict, db: Session) -> list[dict]:
    """Contradictions for every field, each side with its sources."""
    known = {row.id for row in current_evidence(session_id, db)}
    query = select(CandidateValue).where(CandidateValue.task_session_id == session_id)
    candidates = [
        row.model_dump()
        for row in db.exec(query.order_by(CandidateValue.id)).all()
        if row.evidence_id in known
    ]
    tolerances = {f["id"]: f.get("tolerance") for f in definition.get("fields", [])}
    return detectors.contradictions(
        fields, candidates, tolerances, _readings(session_id, db)
    )


def resolved_observations(session_id: int, db: Session) -> set[str]:
    """Keys of the said-versus-seen conflicts the worker has settled."""
    query = select(AuditLog.description).where(
        AuditLog.task_session_id == session_id,
        AuditLog.event_type == OBSERVATION_RESOLVED,
    )
    return {text.split(" | ", 1)[0] for text in db.exec(query).all()}


def observation_key(item: dict) -> str:
    said, seen = item["said"]["evidence_id"], item["seen"]["evidence_id"]
    return f"{item['word']} {said}/{seen}"


def open_observations(session_id: int, db: Session) -> list[dict]:
    rows = [r for r in current_evidence(session_id, db) if r.capture_method != "pack"]
    settled = resolved_observations(session_id, db)
    return [
        item | {"key": observation_key(item)}
        for item in detectors.denials(rows)
        if observation_key(item) not in settled
    ]
