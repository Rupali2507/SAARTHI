import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api.app.core.auth import current_worker
from api.app.core.database import get_session
from api.app.models import Worker
from api.app.schemas.task_pack import TaskPackSchema, TaskStep
from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import (
    assign_task_pack,
    get_all_task_packs,
    get_worker_task_packs,
    register_task_pack,
)

router = APIRouter(prefix="/task-packs", tags=["Task Packs"])


@router.post("/load")
def load_and_register_packs(
    actor: Worker = Depends(current_worker), session: Session = Depends(get_session)
):
    if actor.role == "worker" and not actor.is_demo:
        raise HTTPException(
            status_code=403,
            detail="Sample task packs are reserved for the demo account",
        )
    try:
        task_packs = load_all_task_packs()

        registered = []

        for pack in task_packs:
            saved_pack = register_task_pack(pack, session)
            assign_task_pack(actor.id, saved_pack.id, session)

            registered.append(
                {
                    "pack_id": saved_pack.pack_id,
                    "version": saved_pack.version,
                    "title": saved_pack.title,
                }
            )

        return {
            "message": "Task packs loaded successfully",
            "count": len(registered),
            "task_packs": registered,
        }

    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/")
def list_task_packs(
    actor: Worker = Depends(current_worker), session: Session = Depends(get_session)
):
    packs = (
        get_all_task_packs(session)
        if actor.role == "reviewer"
        else get_worker_task_packs(actor.id, session)
    )

    return [
        {
            "id": pack.id,
            "pack_id": pack.pack_id,
            "version": pack.version,
            "title": pack.title,
        }
        for pack in packs
    ]


@router.post("/start-upload")
def start_upload_session(
    actor: Worker = Depends(current_worker), session: Session = Depends(get_session)
):
    if not actor.is_demo:
        raise HTTPException(status_code=403, detail="Your reviewer assigns tasks")
    from api.app.services.task_session_service import create_task_session

    pack = TaskPackSchema(
        pack_id=f"draft_{uuid.uuid4().hex}",
        version=1,
        title="Upload your task list",
        steps=[TaskStep(id="step_1", instruction="Upload your task list to begin.")],
        fields=[],
    )
    saved_pack = register_task_pack(pack, session)
    assign_task_pack(actor.id, saved_pack.id, session)
    task_session = create_task_session(
        actor.id, saved_pack.pack_id, saved_pack.version, session
    )
    return {"id": task_session.id}
