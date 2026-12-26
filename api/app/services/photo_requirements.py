"""Load a step's photos and work out how far it is towards what the pack asks for."""

import json

from sqlmodel import Session, select

from api.app.models import Evidence
from api.app.services import photo_rules


def step_progress(db: Session, session_id: int, step: dict) -> list[dict]:
    requirements = step.get("photo_requirements", [])
    if not requirements:
        return []
    rows = db.exec(
        select(Evidence).where(
            Evidence.task_session_id == session_id,
            Evidence.step_id == step["id"],
            Evidence.type.in_(["photo", "exception"]),
        )
    ).all()
    replaced = {row.supersedes_id for row in rows if row.type == "photo"}
    accepted = [
        {"subject": row.subject}
        for row in rows
        if row.type == "photo"
        and row.capture_method != "pack"  # supplied, not the worker's observation
        and row.id not in replaced
        and row.quality
        and json.loads(row.quality).get("passed")
    ]
    waived = {row.subject for row in rows if row.type == "exception" and row.subject}
    return photo_rules.progress(requirements, accepted, waived)
