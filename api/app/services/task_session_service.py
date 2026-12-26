import json
from datetime import UTC, datetime

from sqlmodel import Session, select

from api.app.models import (
    AuditLog,
    Observation,
    StepStatus,
    TaskPack,
    TaskSession,
    Worker,
)
from api.app.schemas.task_session import (
    ProgressRead,
    StepStatusRead,
    TaskSessionDetail,
)
from api.app.services import photo_requirements, photo_rules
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
    step_id: str | None = None,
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
        step_id=step_id,
        prev_hash=last.entry_hash if last else GENESIS_HASH,
    )
    entry.entry_hash = compute_hash(entry)
    session.add(entry)
    session.flush()  # so the next entry in this same request sees this one


def get_timeline(
    session_id: int,
    session: Session,
    step_id: str | None = None,
    actor: str | None = None,
) -> list[AuditLog]:
    """Audit entries, oldest first. `actor=worker` also matches `worker:1`."""
    query = select(AuditLog).where(AuditLog.task_session_id == session_id)
    if step_id:
        query = query.where(AuditLog.step_id == step_id)
    if actor:
        query = query.where(
            (AuditLog.actor == actor) | AuditLog.actor.startswith(f"{actor}:")
        )
    return list(session.exec(query.order_by(AuditLog.id)).all())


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
                photos=photo_requirements.step_progress(
                    session, session_id, pack_steps[step.id]
                ),
                reason=row.reason,
                updated_at=row.updated_at,
                instruction=pack_steps[step.id].get("instruction", ""),
                instruction_hi=pack_steps[step.id].get("instruction_hi"),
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
    if new_state == StepState.captured:
        missing = missing_fields(session_id, step_id, task_pack, session)
        if missing:
            raise MoveError(
                409,
                "evidence_incomplete",
                f"Step {step_id} still needs: {', '.join(missing)}.",
                {"missing_field_ids": missing},
            )
        step_definition = next(
            item
            for item in json.loads(task_pack.definition_json)["steps"]
            if item["id"] == step_id
        )
        photo_gaps = photo_rules.gaps(
            photo_requirements.step_progress(session, session_id, step_definition)
        )
        if photo_gaps:
            raise MoveError(
                409,
                "evidence_incomplete",
                f"Step {step_id} still needs a photo: {', '.join(photo_gaps)}.",
                {"missing_photos": photo_gaps},
            )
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
        step_id=step_id,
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


def list_sessions(status: str | None, session: Session):
    """Every session, newest first. Used by the reviewer dashboard."""
    query = select(TaskSession).order_by(TaskSession.id.desc())
    if status:
        query = query.where(TaskSession.status == status)
    return session.exec(query).all()


def missing_fields(session_id: int, step_id: str, pack: TaskPack, db: Session):
    """Required fields of this step that have no current entry yet."""
    definition = json.loads(pack.definition_json)
    required = {
        f["id"] for f in definition.get("fields", []) if f.get("required", True)
    }
    step = next(item for item in definition["steps"] if item["id"] == step_id)
    query = select(Observation.field_id).where(
        Observation.task_session_id == session_id,
        Observation.superseded == False,
    )
    recorded = set(db.exec(query).all())
    return [f for f in step.get("field_ids", []) if f in required - recorded]
