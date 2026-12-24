import json
import math
from datetime import UTC, datetime

from sqlmodel import Session, select

from api.app.models import (
    AuditLog,
    FieldValue,
    StepStatus,
    TaskPack,
    TaskSession,
    Worker,
)
from api.app.schemas.task_session import (
    FieldRead,
    FieldSet,
    ProgressRead,
    StepStatusRead,
    TaskSessionDetail,
)
from api.app.services.audit_chain import GENESIS_HASH, compute_hash, verify_chain
from api.app.services.step_rules import (
    DONE_STATES,
    MoveError,
    StepInfo,
    StepState,
    blocking_steps,
    check_move,
    count_progress,
    current_step_id,
)


def add_audit_log(
    session: Session,
    task_session_id: int,
    event_type: str,
    description: str,
    actor: str = "system",
):
    """Add one entry to the session's hash chain."""
    last = session.exec(
        select(AuditLog)
        .where(AuditLog.task_session_id == task_session_id)
        .order_by(AuditLog.id.desc())
    ).first()

    entry = AuditLog(
        task_session_id=task_session_id,
        event_type=event_type,
        description=description,
        actor=actor,
        prev_hash=last.entry_hash if last else GENESIS_HASH,
    )
    entry.entry_hash = compute_hash(entry)
    session.add(entry)
    session.flush()  # so the next entry in this same request sees this one


def get_timeline(session_id: int, session: Session) -> list[AuditLog]:
    return list(
        session.exec(
            select(AuditLog)
            .where(AuditLog.task_session_id == session_id)
            .order_by(AuditLog.id)
        ).all()
    )


def check_audit_chain(session_id: int, session: Session) -> dict:
    if not session.get(TaskSession, session_id):
        raise ValueError("Task session not found")
    return verify_chain(get_timeline(session_id, session))


def steps_from_pack(task_pack: TaskPack) -> list[StepInfo]:
    """Read the checklist steps out of the pack that was saved in the database."""
    definition = json.loads(task_pack.definition_json)
    return [
        StepInfo(
            id=step["id"],
            mandatory=step.get("mandatory", True),
            after=step.get("after", []),
        )
        for step in definition["steps"]
    ]


def load_step_rows(session: Session, task_session_id: int) -> dict[str, StepStatus]:
    rows = session.exec(
        select(StepStatus).where(StepStatus.task_session_id == task_session_id)
    ).all()
    return {row.step_id: row for row in rows}


def work_out_session_status(steps: list[StepInfo], states: dict[str, StepState]) -> str:
    """The session status always comes from the steps. The app never sets it."""
    if all(state == StepState.pending for state in states.values()):
        return "created"

    if any(
        state in (StepState.needs_attention, StepState.escalated)
        for state in states.values()
    ):
        return "blocked"

    if all(states[step.id] in DONE_STATES for step in steps if step.mandatory):
        return "ready_for_review"

    return "in_progress"


def create_task_session(worker_id: int, pack_id: str, version: int, session: Session):
    worker = session.get(Worker, worker_id)
    if not worker or not worker.is_active:
        raise ValueError("Worker not found or inactive")

    task_pack = session.exec(
        select(TaskPack).where(
            TaskPack.pack_id == pack_id,
            TaskPack.version == version,
            TaskPack.is_active == True,
        )
    ).first()
    if not task_pack:
        raise ValueError("Task pack not found")

    task_session = TaskSession(
        worker_id=worker_id,
        task_pack_id=task_pack.id,
        status="created",
    )
    session.add(task_session)
    session.flush()  # gives the session an id before we use it below

    for step in steps_from_pack(task_pack):
        session.add(StepStatus(task_session_id=task_session.id, step_id=step.id))

    add_audit_log(
        session,
        task_session.id,
        "session_created",
        f"Started {pack_id} v{version}",
        actor=f"worker:{worker_id}",
    )
    session.commit()
    session.refresh(task_session)
    return task_session


def get_task_session(session_id: int, session: Session):
    return session.get(TaskSession, session_id)


def get_worker_sessions(worker_id: int, session: Session):
    return session.exec(
        select(TaskSession).where(TaskSession.worker_id == worker_id)
    ).all()


def get_session_detail(session_id: int, session: Session) -> TaskSessionDetail:
    task_session = session.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")

    task_pack = session.get(TaskPack, task_session.task_pack_id)
    steps = steps_from_pack(task_pack)
    rows = load_step_rows(session, session_id)
    states = {step.id: StepState(rows[step.id].state) for step in steps}
    pack_steps = {
        item["id"]: item for item in json.loads(task_pack.definition_json)["steps"]
    }
    step_list = []
    for step in steps:
        waiting_for = blocking_steps(steps, step.id, states)
        row = rows[step.id]
        step_list.append(
            StepStatusRead(
                step_id=step.id,
                state=row.state,
                mandatory=step.mandatory,
                locked=bool(waiting_for),
                locked_by=waiting_for,
                field_ids=pack_steps[step.id].get("field_ids", []),
                reason=row.reason,
                updated_at=row.updated_at,
                instruction=pack_steps[step.id].get("instruction", ""),
                required_evidence_types=pack_steps[step.id].get(
                    "required_evidence_types", []
                ),
            )
        )

    return TaskSessionDetail(
        id=task_session.id,
        worker_id=task_session.worker_id,
        task_pack_id=task_session.task_pack_id,
        status=task_session.status,
        started_at=task_session.started_at,
        completed_at=task_session.completed_at,
        current_step_id=current_step_id(steps, states),
        progress=ProgressRead(**count_progress(steps, states)),
        steps=step_list,
    )


def move_step(
    session_id: int,
    step_id: str,
    new_state: StepState,
    reason: str | None,
    session: Session,
) -> TaskSessionDetail:
    """Move one step to a new state, if the rules allow it."""
    task_session = session.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")

    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )

    task_pack = session.get(TaskPack, task_session.task_pack_id)
    steps = steps_from_pack(task_pack)
    rows = load_step_rows(session, session_id)

    if step_id not in rows:
        raise ValueError(f"Step '{step_id}' is not part of this session")

    states = {step.id: StepState(rows[step.id].state) for step in steps}

    check_move(steps, step_id, new_state, reason, states)  # raises MoveError if refused

    old_state = states[step_id]
    row = rows[step_id]
    row.state = new_state.value
    row.reason = reason.strip() if reason else None
    row.updated_at = datetime.now(UTC)
    session.add(row)

    states[step_id] = new_state
    task_session.status = work_out_session_status(steps, states)
    if task_session.started_at is None:
        task_session.started_at = datetime.now(UTC)
    session.add(task_session)

    add_audit_log(
        session,
        session_id,
        "step_moved",
        f"{step_id}: {old_state.value} -> {new_state.value}",
        actor=f"worker:{task_session.worker_id}",
    )
    session.commit()

    return get_session_detail(session_id, session)


def submit_session(session_id: int, session: Session) -> TaskSessionDetail:
    """Close the session for review. Only allowed when nothing is left open."""
    task_session = session.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")

    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )

    task_pack = session.get(TaskPack, task_session.task_pack_id)
    steps = steps_from_pack(task_pack)
    rows = load_step_rows(session, session_id)
    states = {step.id: StepState(rows[step.id].state) for step in steps}

    still_open = [
        step.id
        for step in steps
        if (step.mandatory and states[step.id] not in DONE_STATES)
        or states[step.id] in (StepState.needs_attention, StepState.escalated)
    ]
    if still_open:
        raise MoveError(
            409,
            "mandatory_pending",
            "Some steps are not finished yet",
            {"steps": still_open},
        )

    task_session.status = "submitted"
    task_session.completed_at = datetime.now(UTC)
    session.add(task_session)
    add_audit_log(
        session,
        session_id,
        "session_submitted",
        "Session submitted for review",
        actor=f"worker:{task_session.worker_id}",
    )
    session.commit()

    return get_session_detail(session_id, session)


def fields_from_pack(task_pack: TaskPack) -> list[dict]:
    return json.loads(task_pack.definition_json).get("fields", [])


def get_fields(session_id: int, session: Session) -> list[FieldRead]:
    """Every field the pack asks for, with the value recorded so far (or None)."""
    task_session = session.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")

    task_pack = session.get(TaskPack, task_session.task_pack_id)
    saved = {
        row.field_id: row
        for row in session.exec(
            select(FieldValue).where(FieldValue.task_session_id == session_id)
        ).all()
    }

    result = []
    for field in fields_from_pack(task_pack):
        row = saved.get(field["id"])
        result.append(
            FieldRead(
                field_id=field["id"],
                label=field["label"],
                type=field["type"],
                required=field.get("required", True),
                unit=field.get("unit"),
                value=row.value if row else None,
                source_type=row.source_type if row else None,
                source_ref=row.source_ref if row else None,
                confidence=row.confidence if row else None,
                updated_at=row.updated_at if row else None,
            )
        )
    return result


def set_field(
    session_id: int, field_id: str, data: FieldSet, session: Session
) -> FieldRead:
    task_session = session.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")

    if task_session.status == "submitted":
        raise MoveError(
            409, "session_closed", "This session has already been submitted"
        )

    task_pack = session.get(TaskPack, task_session.task_pack_id)
    field = next((f for f in fields_from_pack(task_pack) if f["id"] == field_id), None)
    if field is None:
        raise ValueError(f"Field '{field_id}' is not part of this task pack")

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

    row = session.exec(
        select(FieldValue).where(
            FieldValue.task_session_id == session_id, FieldValue.field_id == field_id
        )
    ).first()

    if row is None:
        row = FieldValue(
            task_session_id=session_id, field_id=field_id, value=value, source_type=""
        )
        description = f"{field_id} = {value} ({data.source_type})"
    else:
        description = f"{field_id}: {row.value} -> {value} ({data.source_type})"

    row.value = value
    row.source_type = data.source_type
    row.source_ref = data.source_ref
    row.confidence = data.confidence
    row.updated_at = datetime.now(UTC)
    session.add(row)

    add_audit_log(
        session,
        session_id,
        "field_set",
        description,
        actor=f"worker:{task_session.worker_id}",
    )
    session.commit()

    return next(f for f in get_fields(session_id, session) if f.field_id == field_id)


def list_sessions(status: str | None, session: Session):
    """Every session, newest first. Used by the reviewer dashboard."""
    query = select(TaskSession).order_by(TaskSession.id.desc())
    if status:
        query = query.where(TaskSession.status == status)
    return session.exec(query).all()
