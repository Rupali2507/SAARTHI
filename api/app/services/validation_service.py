"""Apply the task pack's rules to one session's current values."""

import json

from sqlmodel import Session, select

from api.app.models import AuditLog, Evidence, TaskPack, TaskSession
from api.app.services import calculations, detectors, rules
from api.app.services.escalation_service import list_for
from api.app.services.evidence_service import get_fields
from api.app.services.extraction_service import list_candidates
from api.app.services.readiness import readiness
from api.app.services.task_session_service import add_audit_log, get_session_detail


def _log_changes(session_id: int, results: list[dict], db: Session) -> None:
    """Write a rule's result only when it differs from the last one written."""
    query = select(AuditLog).where(
        AuditLog.task_session_id == session_id, AuditLog.event_type == "rule_result"
    )
    last = dict(
        row.description.split(": ", 1)
        for row in db.exec(query.order_by(AuditLog.id)).all()
    )
    changed = False
    for item in results:
        rule, result = str(item["rule_id"]), item["result"]
        if last.get(rule, rules.CANNOT_EVALUATE) != result:
            add_audit_log(db, session_id, "rule_result", f"{rule}: {result}")
            changed = True
    if changed:
        db.commit()


def validate_session(session_id: int, db: Session) -> dict:
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")
    pack = db.get(TaskPack, task_session.task_pack_id)
    definition = json.loads(pack.definition_json)
    fields = {field.field_id: field for field in get_fields(session_id, db)}

    values = {field_id: field.value for field_id, field in fields.items()}
    steps = get_session_detail(session_id, db).steps
    field_ids = {s["id"]: s.get("field_ids") or [] for s in definition["steps"]}
    photographed = {
        field_id
        for step in steps
        if step.photos and all(p.met and not p.waived for p in step.photos)
        for field_id in field_ids.get(step.step_id, [])
    }
    results = rules.evaluate(
        definition.get("validation_rules", []), values, photographed
    )
    query = select(Evidence).where(Evidence.task_session_id == session_id)
    evidence = db.exec(query.order_by(Evidence.id)).all()
    for item in results:  # so a reviewer can trace each result to its source
        field = fields.get(item["field_id"])
        item["label"] = field.label if field else item["field_id"]
        item["status"] = field.status if field else None
        item["evidence_ids"] = field.evidence_ids if field else []

    outcomes = (rules.PASS, rules.FAIL, rules.CANNOT_EVALUATE)
    report = {
        "summary": {
            outcome: sum(item["result"] == outcome for item in results)
            for outcome in outcomes
        },
        "rules": results,
        "calculations": calculations.run(
            definition.get("calculations", []),
            values,
            {f["id"]: f for f in definition.get("fields", [])},
        ),
        "contradictions": detectors.contradictions(
            list(fields.values()),
            list_candidates(session_id, db),
            {f["id"]: f.get("tolerance") for f in definition.get("fields", [])},
        ),
        "unreadable": detectors.unreadable(evidence, field_ids),
        "missing": detectors.missing(list(fields.values()), steps),
    }
    types = {row.id: row.type for row in evidence}
    for item in report["contradictions"]:
        detectors.suggest(item["sides"], types)
    report["observations"] = detectors.denials(evidence)
    report["missing"] += detectors.unsupported_steps(
        steps, evidence, list(fields.values()), field_ids
    )
    _log_changes(session_id, results, db)
    questions = sum(item["status"] == "open" for item in list_for(session_id, db))
    report["readiness"] = readiness(list(fields.values()), report, questions)
    return report
