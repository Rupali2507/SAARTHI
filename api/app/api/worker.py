from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from api.app.core.database import get_session
from api.app.models import Worker
from api.app.schemas.worker import WorkerCreate, WorkerRead,WorkerUpdate


router = APIRouter(prefix="/workers", tags=["Workers"])

@router.post("/",response_model=WorkerRead)
def create_worker(
    worker_data: WorkerCreate,
    session: Session = Depends(get_session)
):
    worker =Worker(**worker_data.model_dump())
    session.add(worker)
    session.commit()
    session.refresh(worker)

    return worker

@router.get("/",response_model=list[WorkerRead])
def get_workers(session: Session=Depends(get_session)):
    workers=session.exec(select(Worker)).all()
    return workers

@router.patch("/{worker_id}", response_model=WorkerRead)
def update_worker(
    worker_id: int,
    worker_data: WorkerUpdate,
    session: Session = Depends(get_session)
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
def deactivate_worker(
    worker_id: int,
    session: Session = Depends(get_session)
):
    worker = session.get(Worker, worker_id)

    if not worker:
        raise HTTPException(status_code=404, detail="Worker not found")

    worker.is_active = False

    session.add(worker)
    session.commit()

    return {"message": "Worker deactivated successfully"}

    