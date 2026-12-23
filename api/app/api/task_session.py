from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.schemas.task_session import (
    TaskSessionCreate,
    TaskSessionRead
)
from api.app.services.task_session_service import (
    create_task_session,
    get_task_session,
    get_worker_sessions
)

router = APIRouter(
    prefix="/task-sessions",
    tags=["Task Sessions"]
)


@router.post("/", response_model=TaskSessionRead)
def start_task_session(
    data: TaskSessionCreate,
    session: Session = Depends(get_session)
):
    try:
        return create_task_session(
            data.worker_id,
            data.pack_id,
            data.version,
            session
        )

    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("/{session_id}", response_model=TaskSessionRead)
def read_task_session(
    session_id: int,
    session: Session = Depends(get_session)
):
    task_session = get_task_session(session_id, session)

    if not task_session:
        raise HTTPException(
            status_code=404,
            detail="Task session not found"
        )

    return task_session


@router.get("/worker/{worker_id}", response_model=list[TaskSessionRead])
def read_worker_sessions(
    worker_id: int,
    session: Session = Depends(get_session)
):
    return get_worker_sessions(worker_id, session)