from datetime import datetime, timezone

from sqlmodel import Session, select

from api.app.models import Worker, TaskPack, TaskSession


def create_task_session(
    worker_id: int,
    pack_id: str,
    version: int,
    session: Session
):
    worker = session.get(Worker, worker_id)

    if not worker or not worker.is_active:
        raise ValueError("Worker not found or inactive")

    statement = select(TaskPack).where(
        TaskPack.pack_id == pack_id,
        TaskPack.version == version,
        TaskPack.is_active == True
    )

    task_pack = session.exec(statement).first()

    if not task_pack:
        raise ValueError("Task pack not found or inactive")

    task_session = TaskSession(
        worker_id=worker.id,
        task_pack_id=task_pack.id,
        status="in_progress",
        started_at=datetime.now(timezone.utc)
    )

    session.add(task_session)
    session.commit()
    session.refresh(task_session)

    return task_session


def get_task_session(
    session_id: int,
    session: Session
):
    return session.get(TaskSession, session_id)


def get_worker_sessions(
    worker_id: int,
    session: Session
):
    statement = select(TaskSession).where(
        TaskSession.worker_id == worker_id
    )

    return session.exec(statement).all()