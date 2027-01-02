"""The reviewer's side: see a worker, issue tasks, and review submitted work."""

import json
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import Session, select

from api.app.core.auth import current_worker
from api.app.core.database import get_session
from api.app.models import AuditLog, TaskPack, TaskSession, Worker, WorkerTaskPack
from api.app.services import tasklist_import_service as tasklist
from api.app.services import tasklist_llm
from api.app.services.step_rules import MoveError
from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import assign_task_pack, register_task_pack
from api.app.services.task_session_service import add_audit_log


def reviewer_only(actor: Worker = Depends(current_worker)) -> Worker:
    if actor.role != "reviewer":
        raise HTTPException(status_code=403, detail="Only a reviewer can do this")
    return actor


router = APIRouter(prefix="/reviewer", tags=["Reviewer"])
# Read by the worker too; the access guard limits workers to their own sessions.
shared = APIRouter(tags=["Reviewer"])


def _worker(worker_id: int, db: Session) -> Worker:
    worker = db.get(Worker, worker_id)
    if not worker or worker.role != "worker":
        raise HTTPException(status_code=404, detail="Worker not found")
    return worker


def _pack(pack: TaskPack) -> dict:
    return {
        "id": pack.id,
        "title": pack.title,
        "steps": [s["instruction"] for s in json.loads(pack.definition_json)["steps"]],
    }


def _review(session_id: int, db: Session) -> dict | None:
    entry = db.exec(
        select(AuditLog)
        .where(
            AuditLog.task_session_id == session_id,
            AuditLog.event_type.in_(["review_accepted", "review_needs_changes"]),
        )
        .order_by(AuditLog.id.desc())
    ).first()
    if not entry:
        return None
    return {
        "decision": entry.event_type.removeprefix("review_"),
        "comment": entry.description,
    }


@router.get("/workers/{worker_id}")
def worker_profile(
    worker_id: int,
    actor: Worker = Depends(reviewer_only),
    db: Session = Depends(get_session),
):
    worker = _worker(worker_id, db)
    for definition in load_all_task_packs():  # make the sample packs assignable
        register_task_pack(definition, db)

    assigned = set(
        db.exec(
            select(WorkerTaskPack.task_pack_id).where(
                WorkerTaskPack.worker_id == worker_id
            )
        ).all()
    )
    packs = db.exec(
        select(TaskPack)
        .where(TaskPack.is_active == True, ~TaskPack.pack_id.startswith("draft_"))
        .order_by(TaskPack.id)
    ).all()
    sessions = db.exec(
        select(TaskSession)
        .where(TaskSession.worker_id == worker_id)
        .order_by(TaskSession.id.desc())
    ).all()
    return {
        "id": worker.id,
        "name": worker.name,
        "phone": worker.phone,
        "assigned": [_pack(p) for p in packs if p.id in assigned],
        "available": [
            _pack(p)
            for p in packs
            # A list issued to one worker is not offered to the others.
            if p.id not in assigned and not p.pack_id.startswith("issued_")
        ],
        "sessions": [
            {
                "id": s.id,
                "title": db.get(TaskPack, s.task_pack_id).title,
                "status": s.status,
                "review": _review(s.id, db),
            }
            for s in sessions
        ],
    }


@router.put("/workers/{worker_id}/packs/{pack_id}", status_code=204)
def assign(
    worker_id: int,
    pack_id: int,
    actor: Worker = Depends(reviewer_only),
    db: Session = Depends(get_session),
):
    _worker(worker_id, db)
    if not db.get(TaskPack, pack_id):
        raise HTTPException(status_code=404, detail="Task not found")
    assign_task_pack(worker_id, pack_id, db)


@router.delete("/workers/{worker_id}/packs/{pack_id}", status_code=204)
def unassign(
    worker_id: int,
    pack_id: int,
    actor: Worker = Depends(reviewer_only),
    db: Session = Depends(get_session),
):
    """Stops new starts. Work already done stays."""
    row = db.exec(
        select(WorkerTaskPack).where(
            WorkerTaskPack.worker_id == worker_id,
            WorkerTaskPack.task_pack_id == pack_id,
        )
    ).first()
    if row:
        db.delete(row)
        db.commit()


@router.post("/workers/{worker_id}/tasklist", status_code=201)
def issue_tasklist(
    worker_id: int,
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
    actor: Worker = Depends(reviewer_only),
    db: Session = Depends(get_session),
):
    """Turn an uploaded or typed list into a task and assign it."""
    _worker(worker_id, db)
    if (file is None) == (text is None):
        raise HTTPException(status_code=422, detail="Send a file or typed text")
    try:
        if file is not None:
            name, kind = file.filename, file.content_type
            data = file.file.read(tasklist.MAX_TASKLIST_BYTES + 1)
        else:
            name, kind = tasklist.pasted_name(None), "text/plain"
            data = text.encode("utf-8")
        title = name.rsplit(".", 1)[0]
        content = tasklist._uploaded_text(name, kind, data)
        definition = tasklist_llm.understand(
            content, title, None, db
        ) or tasklist.parse_tasklist(content, title)
    except MoveError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message)

    definition = definition.model_copy(
        update={"pack_id": f"issued_{uuid.uuid4().hex[:10]}"}
    )
    pack = register_task_pack(definition, db)
    assign_task_pack(worker_id, pack.id, db)
    return _pack(pack)


class Review(BaseModel):
    decision: str  # accepted or needs_changes
    comment: str = ""


@router.post("/sessions/{session_id}/review")
def review(
    session_id: int,
    data: Review,
    actor: Worker = Depends(reviewer_only),
    db: Session = Depends(get_session),
):
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise HTTPException(status_code=404, detail="Task session not found")
    if task_session.status != "submitted":
        raise HTTPException(status_code=409, detail="Only submitted work is reviewed")
    comment = data.comment.strip()
    if data.decision not in ("accepted", "needs_changes"):
        raise HTTPException(status_code=422, detail="Unknown decision")
    if data.decision == "needs_changes":
        if len(comment) < 3:
            raise HTTPException(status_code=422, detail="Say what needs changing")
        task_session.status = "in_progress"  # the worker can correct and resubmit
        task_session.completed_at = None
        db.add(task_session)

    add_audit_log(
        db,
        session_id,
        f"review_{data.decision}",
        comment or "Accepted",
        actor=f"reviewer:{actor.id}",
    )
    db.commit()
    return _review(session_id, db)


@shared.get("/task-sessions/{session_id}/review")
def read_review(session_id: int, db: Session = Depends(get_session)):
    return _review(session_id, db)
