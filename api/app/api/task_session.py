from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from api.app.core.auth import current_worker
from api.app.core.database import get_session
from api.app.models import TaskPack, TaskSession, Worker, WorkerTaskPack
from api.app.schemas.task_session import (
    FieldRead,
    FieldSet,
    StepMove,
    TaskSessionCreate,
    TaskSessionDetail,
    TaskSessionRead,
)
from api.app.services import pack_assets, tasklist_import_service
from api.app.services.escalation_service import list_for, list_open, reply
from api.app.services.evidence_service import get_fields, set_field
from api.app.services.metrics_service import summarise
from api.app.services.step_rules import MoveError
from api.app.services.task_pack_service import assign_task_pack
from api.app.services.task_session_service import (
    check_audit_chain,
    create_task_session,
    get_session_detail,
    get_task_session,
    get_timeline,
    get_worker_sessions,
    list_sessions,
    move_step,
    submit_session,
)
from api.app.services.tasklist_import_service import MAX_TASKLIST_BYTES
from api.app.services.validation_service import validate_session

router = APIRouter(prefix="/task-sessions", tags=["Task Sessions"])


def _tasklist_error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status, detail={"code": code, "message": message, "details": {}}
    )


@router.post("/{session_id}/tasklist", response_model=TaskSessionDetail)
def upload_tasklist(
    session_id: int,
    file: UploadFile | None = File(None),
    text: str | None = Form(None),  # a checklist typed or pasted instead of a file
    title: str | None = Form(None),  # name for a pasted checklist
    actor: Worker = Depends(current_worker),
    session: Session = Depends(get_session),
):
    """Start a worker's checklist, from an uploaded file or from pasted text."""
    if file is not None and text is not None:
        raise _tasklist_error(422, "choose_one", "Send a file or typed text, not both")
    if file is None and text is None:
        raise _tasklist_error(
            422, "tasklist_required", "Add a file or type your task list"
        )
    if file is not None:
        filename, content_type = file.filename, file.content_type
        data = file.file.read(MAX_TASKLIST_BYTES + 1)
    else:
        filename, content_type = (
            tasklist_import_service.pasted_name(title),
            "text/plain",
        )
        data = text.encode("utf-8")
    task_session = session.get(TaskSession, session_id)
    old_pack = (
        session.get(TaskPack, task_session.task_pack_id) if task_session else None
    )
    try:
        result = tasklist_import_service.replace_created_session_tasklist(
            session_id, filename, content_type, data, session
        )
        imported_session = session.get(TaskSession, result.id)
        if imported_session:
            assign_task_pack(actor.id, imported_session.task_pack_id, session)
        if old_pack and old_pack.pack_id.startswith("draft_"):
            old_pack.is_active = False
            session.add(old_pack)
            session.commit()
        return result
    except MoveError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={
                "code": error.code,
                "message": error.message,
                "details": error.details,
            },
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/", response_model=list[TaskSessionRead])
def list_all_sessions(
    status: str | None = None,
    actor: Worker = Depends(current_worker),
    session: Session = Depends(get_session),
):
    if actor.role == "reviewer":
        return list_sessions(status, session)
    rows = get_worker_sessions(actor.id, session)
    return [row for row in rows if status is None or row.status == status]


@router.post("/", response_model=TaskSessionDetail)
def start_task_session(
    data: TaskSessionCreate,
    actor: Worker = Depends(current_worker),
    session: Session = Depends(get_session),
):
    if actor.role != "worker" or data.worker_id != actor.id:
        raise HTTPException(
            status_code=403,
            detail="You can only start tasks in your own workspace",
        )
    pack = session.exec(
        select(TaskPack).where(
            TaskPack.pack_id == data.pack_id,
            TaskPack.version == data.version,
            TaskPack.is_active == True,
        )
    ).first()
    if not pack:
        raise HTTPException(status_code=404, detail="Task pack not found")
    assigned = session.exec(
        select(WorkerTaskPack).where(
            WorkerTaskPack.worker_id == actor.id,
            WorkerTaskPack.task_pack_id == pack.id,
        )
    ).first()
    if not assigned:
        raise HTTPException(status_code=404, detail="Task pack not found")
    try:
        task_session = create_task_session(
            data.worker_id, data.pack_id, data.version, session
        )
        pack_assets.load(task_session.id, session)
        return get_session_detail(task_session.id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/worker/{worker_id}", response_model=list[TaskSessionRead])
def list_worker_sessions(worker_id: int, session: Session = Depends(get_session)):
    return get_worker_sessions(worker_id, session)


@router.get("/{session_id}", response_model=TaskSessionDetail)
def read_task_session(session_id: int, session: Session = Depends(get_session)):
    try:
        return get_session_detail(session_id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{session_id}/steps/{step_id}/move", response_model=TaskSessionDetail)
def move_task_step(
    session_id: int,
    step_id: str,
    move: StepMove,
    session: Session = Depends(get_session),
):
    try:
        return move_step(session_id, step_id, move.state, move.reason, session)
    except MoveError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={
                "code": error.code,
                "message": error.message,
                "details": error.details,
            },
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post("/{session_id}/submit", response_model=TaskSessionDetail)
def submit_task_session(session_id: int, session: Session = Depends(get_session)):
    try:
        return submit_session(session_id, session)
    except MoveError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={
                "code": error.code,
                "message": error.message,
                "details": error.details,
            },
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}/metrics")
def read_session_metrics(session_id: int, session: Session = Depends(get_session)):
    """Latency and cost totals for one task session."""
    if not get_task_session(session_id, session):
        raise HTTPException(status_code=404, detail="Task session not found")
    return summarise(session, session_id)


@router.get("/{session_id}/timeline")
def read_timeline(
    session_id: int,
    step_id: str | None = None,
    actor: str | None = None,
    session: Session = Depends(get_session),
):
    return [
        {
            "id": entry.id,
            "step_id": entry.step_id,
            "event_type": entry.event_type,
            "description": entry.description,
            "actor": entry.actor,
            "created_at": entry.created_at,
            "entry_hash": entry.entry_hash,
        }
        for entry in get_timeline(session_id, session, step_id, actor)
    ]


@router.get("/{session_id}/audit/verify")
def verify_audit(session_id: int, session: Session = Depends(get_session)):
    try:
        return check_audit_chain(session_id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}/fields", response_model=list[FieldRead])
def read_fields(session_id: int, session: Session = Depends(get_session)):
    try:
        return get_fields(session_id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.put("/{session_id}/fields/{field_id}", response_model=FieldRead)
def save_field(
    session_id: int,
    field_id: str,
    data: FieldSet,
    session: Session = Depends(get_session),
):
    try:
        return set_field(session_id, field_id, data, session)
    except MoveError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={
                "code": error.code,
                "message": error.message,
                "details": error.details,
            },
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}/validation")
def read_validation(session_id: int, session: Session = Depends(get_session)):
    try:
        return validate_session(session_id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}/escalations")
def read_escalations(session_id: int, session: Session = Depends(get_session)):
    return list_for(session_id, session)


class ReviewerReply(BaseModel):
    response: str


def _reviewer_only(worker: Worker) -> None:
    if worker.role != "reviewer":
        raise HTTPException(status_code=403, detail="Only a reviewer can do this")


@router.get("/escalations/open")
def read_open_escalations(
    worker: Worker = Depends(current_worker),
    session: Session = Depends(get_session),
):
    _reviewer_only(worker)
    return list_open(session)


@router.post("/{session_id}/escalations/{escalation_id}/reply")
def answer_escalation(
    session_id: int,
    escalation_id: int,
    data: ReviewerReply,
    worker: Worker = Depends(current_worker),
    session: Session = Depends(get_session),
):
    _reviewer_only(worker)
    try:
        return reply(session_id, escalation_id, data.response, worker.id, session)
    except MoveError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": error.message, "details": {}},
        )
