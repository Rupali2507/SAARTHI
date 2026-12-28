import json

from sqlmodel import Session, select

from api.app.models import TaskPack, WorkerTaskPack
from api.app.schemas.task_pack import TaskPackSchema


def register_task_pack(task_pack: TaskPackSchema, session: Session):
    statement = select(TaskPack).where(
        TaskPack.pack_id == task_pack.pack_id, TaskPack.version == task_pack.version
    )

    existing_pack = session.exec(statement).first()

    definition = json.dumps(task_pack.model_dump(mode="json"))

    if existing_pack:
        existing_pack.title = task_pack.title
        existing_pack.definition_json = definition
        existing_pack.is_active = True

        session.add(existing_pack)
        session.commit()
        session.refresh(existing_pack)

        return existing_pack

    db_pack = TaskPack(
        pack_id=task_pack.pack_id,
        version=task_pack.version,
        title=task_pack.title,
        definition_json=definition,
    )

    session.add(db_pack)
    session.commit()
    session.refresh(db_pack)

    return db_pack


def get_all_task_packs(session: Session):
    statement = select(TaskPack).where(TaskPack.is_active == True)

    return session.exec(statement).all()


def assign_task_pack(worker_id: int, task_pack_id: int, session: Session) -> None:
    existing = session.exec(
        select(WorkerTaskPack).where(
            WorkerTaskPack.worker_id == worker_id,
            WorkerTaskPack.task_pack_id == task_pack_id,
        )
    ).first()
    if existing:
        return
    session.add(WorkerTaskPack(worker_id=worker_id, task_pack_id=task_pack_id))
    session.commit()


def get_worker_task_packs(worker_id: int, session: Session):
    statement = (
        select(TaskPack)
        .join(WorkerTaskPack, WorkerTaskPack.task_pack_id == TaskPack.id)
        .where(
            WorkerTaskPack.worker_id == worker_id,
            TaskPack.is_active == True,
            ~TaskPack.pack_id.startswith("draft_"),
        )
        .order_by(TaskPack.id)
    )
    return session.exec(statement).all()
