from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from api.app.core.auth import current_worker
from api.app.core.database import get_session
from api.app.models import Worker
from api.app.schemas.worker import WorkerRead, WorkerUpdate

router = APIRouter(prefix="/workers", tags=["Workers"])


@router.get("/", response_model=list[WorkerRead])
def get_workers(
    actor: Worker = Depends(current_worker), session: Session = Depends(get_session)
):
    if actor.role == "reviewer":
        return session.exec(select(Worker)).all()
    return [actor]


@router.patch("/{worker_id}", response_model=WorkerRead)
def update_worker(
    worker_id: int, worker_data: WorkerUpdate, session: Session = Depends(get_session)
):
    worker = session.get(Worker, worker_id)

    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found")

    update_data = worker_data.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(worker, key, value)

    session.add(worker)
    session.commit()
    session.refresh(worker)

    return worker


@router.delete("/{worker_id}")
def deactivate_worker(worker_id: int, session: Session = Depends(get_session)):
    worker = session.get(Worker, worker_id)

    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found")

    worker.is_active = False

    session.add(worker)
    session.commit()

    return {"message": "Worker deactivated successfully"}
