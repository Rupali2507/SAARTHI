"""Apply the task pack's rules to one session's current values."""

import json

from sqlmodel import Session, select

from api.app.models import Evidence, TaskPack, TaskSession
from api.app.services import (
    calculations,
    conflicts,
    detectors,
    rule_runner,
    rules,
)
from api.app.services.escalation_service import list_for
from api.app.services.evidence_service import get_fields
from api.app.services.readiness import readiness
from api.app.services.task_session_service import get_session_detail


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
    declared = definition.get("validation_rules", [])
    results = rules.evaluate(
        declared, values, rule_runner.photographed(session_id, definition, db)
    )
    query = select(Evidence).where(Evidence.task_session_id == session_id)
    evidence = db.exec(query.order_by(Evidence.id)).all()
    for item, rule in zip(results, declared, strict=True):  # traceable by a reviewer
        item["description"] = rule.get("description") or rules.describe(rule, fields)
        item["inputs"] = [
            {
                "field_id": key,
                "label": fields[key].label,
                "value": fields[key].value,
                "evidence_ids": fields[key].evidence_ids,
            }
            for key in (rule.get("field"), rule.get("other"))
            if key in fields
        ]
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
        "contradictions": conflicts.find(
            session_id, list(fields.values()), definition, db
        ),
        "unreadable": detectors.unreadable(evidence, field_ids),
        "missing": detectors.missing(list(fields.values()), steps),
    }
    types = {row.id: row.type for row in evidence}
    for item in report["contradictions"]:
        detectors.suggest(item["sides"], types)
    report["observations"] = conflicts.open_observations(session_id, db)
    for item in report["unreadable"]:
        item["labels"] = [fields[i].label for i in item["field_ids"] if i in fields]
    report["missing"] += detectors.unsupported_steps(
        steps, evidence, list(fields.values()), field_ids
    )
    rule_runner.log_changes(session_id, results, report["calculations"], db)
    questions = sum(item["status"] == "open" for item in list_for(session_id, db))
    report["readiness"] = readiness(list(fields.values()), report, questions)
    return report
