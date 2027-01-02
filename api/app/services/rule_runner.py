"""Re-run the pack's rules and calculations the moment a value or photo changes.

Only the ones that use what changed are run. Each new result goes into the audit log
with its inputs, so a reviewer can recompute it by hand.
"""

import json

from sqlmodel import Session, select

from api.app.models import AuditLog, Observation, TaskPack, TaskSession
from api.app.services import calculations, rules
from api.app.services.task_session_service import add_audit_log, get_session_detail


def photographed(session_id: int, definition: dict, db: Session) -> set[str]:
    """Fields whose step has every photo it asks for, none of them waived."""
    field_ids = {s["id"]: s.get("field_ids") or [] for s in definition["steps"]}
    return {
        field_id
        for step in get_session_detail(session_id, db).steps
        if step.photos and all(p.met and not p.waived for p in step.photos)
        for field_id in field_ids.get(step.step_id, [])
    }


def _logged(session_id: int, event: str, db: Session) -> dict[str, str]:
    """The newest logged text for each rule or calculation id."""
    query = select(AuditLog).where(
        AuditLog.task_session_id == session_id, AuditLog.event_type == event
    )
    return dict(
        row.description.split(": ", 1)
        for row in db.exec(query.order_by(AuditLog.id)).all()
    )


def log_changes(
    session_id: int, results: list[dict], computed: list[dict], db: Session
) -> None:
    """Write a result only when it differs from the last one written."""
    entries = [
        ("rule_result", str(r["rule_id"]), r["result"], rules.CANNOT_EVALUATE)
        for r in results
    ]
    for item in computed:
        inputs = ", ".join(f"{i['name']}={i['value']}" for i in item["inputs"])
        missing = any(i["value"] is None for i in item["inputs"])
        text = f"{item['formula']} [{inputs}] -> {item['result']} {item['unit'] or ''}"
        entries.append(
            (
                "calculation_result",
                str(item["calculation_id"]),
                text.strip(),
                None if not missing else text.strip(),
            )
        )

    last = {
        event: _logged(session_id, event, db)
        for event in ("rule_result", "calculation_result")
    }
    changed = False
    for event, key, text, unwritten in entries:
        if last[event].get(key, unwritten) != text:
            add_audit_log(db, session_id, event, f"{key}: {text}", actor="system")
            changed = True
    if changed:
        db.commit()


def rerun(session_id: int, changed: set[str], db: Session) -> None:
    """Evaluate the rules and calculations that use any of the changed fields."""
    task_session = db.get(TaskSession, session_id)
    definition = json.loads(db.get(TaskPack, task_session.task_pack_id).definition_json)
    affected = [
        rule
        for rule in definition.get("validation_rules", [])
        if {rule.get("field"), rule.get("other")} & changed
    ]
    sums = [
        item
        for item in definition.get("calculations", [])
        if set(item.get("inputs", {}).values()) & changed
    ]
    if not affected and not sums:
        return
    query = select(Observation).where(
        Observation.task_session_id == session_id,
        Observation.superseded == False,
    )
    values = {row.field_id: row.value for row in db.exec(query).all()}
    seen = photographed(session_id, definition, db)
    fields = {f["id"]: f for f in definition.get("fields", [])}
    log_changes(
        session_id,
        rules.evaluate(affected, values, seen),
        calculations.run(sums, values, fields),
        db,
    )
