"""Record questions that need a qualified person. Nothing here judges the answer."""

import json
from datetime import UTC, datetime

from sqlmodel import Session, select

from api.app.models import Escalation, TaskSession
from api.app.services.evidence_service import get_fields
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

REASON = "Asked for a safety, technical or compliance conclusion"


def _open_one(session_id: int, question: str, db: Session) -> Escalation | None:
    query = select(Escalation).where(
        Escalation.task_session_id == session_id,
        Escalation.question == question,
        Escalation.status == "open",
    )
    return db.exec(query).first()


def create(
    session_id: int,
    question: str,
    step_id: str | None,
    db: Session,
    reason: str = REASON,
):
    """Add one open escalation. Asking the same thing again does not add another."""
    existing = _open_one(session_id, question, db)
    if existing:
        return existing

    evidence = sorted(
        {i for field in get_fields(session_id, db) for i in field.evidence_ids}
    )
    item = Escalation(
        task_session_id=session_id,
        step_id=step_id,
        question=question,
        reason=reason,
        evidence_ids=json.dumps(evidence),
    )
    db.add(item)
    db.flush()
    worker = db.get(TaskSession, session_id).worker_id
    add_audit_log(
        db,
        session_id,
        "escalation_created",
        f"escalation {item.id}: {question}",
        actor=f"worker:{worker}",
        step_id=step_id,
    )
    return item


def _read(item: Escalation) -> dict:
    return item.model_dump() | {"evidence_ids": json.loads(item.evidence_ids)}


def list_for(session_id: int, db: Session) -> list[dict]:
    query = (
        select(Escalation)
        .where(Escalation.task_session_id == session_id)
        .order_by(Escalation.id)
    )
    return [_read(item) for item in db.exec(query)]


def list_open(db: Session) -> list[dict]:
    query = (
        select(Escalation).where(Escalation.status == "open").order_by(Escalation.id)
    )
    return [_read(item) for item in db.exec(query)]


def reply(
    session_id: int, escalation_id: int, text: str, reviewer_id: int, db: Session
) -> dict:
    """Store the reviewer's own words. The copilot never writes or changes them."""
    item = db.get(Escalation, escalation_id)
    if not item or item.task_session_id != session_id:
        raise MoveError(404, "not_found", "Question not found")
    if item.status != "open":
        raise MoveError(409, "already_answered", "This question was already answered")
    text = text.strip()
    if not text:
        raise MoveError(422, "invalid_value", "The reply cannot be empty")

    item.response = text
    item.status = "answered"
    item.answered_at = datetime.now(UTC)
    db.add(item)
    add_audit_log(
        db,
        session_id,
        "escalation_answered",
        f"escalation {item.id}: {text}",
        actor=f"reviewer:{reviewer_id}",
        step_id=item.step_id,
    )
    db.commit()
    db.refresh(item)
    return _read(item)
