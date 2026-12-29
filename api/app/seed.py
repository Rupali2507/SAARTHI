"""First-run data for a new deployment: demo account, sample packs and reviewer."""

import os
import secrets

from sqlmodel import Session, select

from api.app.core.auth import hash_password
from api.app.core.database import engine
from api.app.models import Worker
from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import assign_task_pack, register_task_pack


def seed() -> None:
    with Session(engine) as db:
        demo = db.exec(select(Worker).where(Worker.is_demo == True)).first()
        if not demo:
            demo = Worker(
                name="Demo Worker",
                phone="0000000000",
                role="worker",
                is_active=True,
                is_demo=True,
                password_hash=hash_password(secrets.token_urlsafe(32)),
            )
            db.add(demo)
            db.commit()
            db.refresh(demo)
        for pack in load_all_task_packs():
            assign_task_pack(demo.id, register_task_pack(pack, db).id, db)
        db.commit()
        add_reviewer(db)


def add_reviewer(db: Session) -> None:
    """Sign-up only creates workers, so the reviewer comes from the settings."""
    phone, password = os.getenv("REVIEWER_PHONE"), os.getenv("REVIEWER_PASSWORD")
    if not phone or not password:
        return
    if db.exec(select(Worker).where(Worker.phone == phone)).first():
        return
    db.add(
        Worker(
            name="Reviewer",
            phone=phone,
            role="reviewer",
            is_active=True,
            is_demo=False,
            password_hash=hash_password(password),
        )
    )
    db.commit()


if __name__ == "__main__":
    seed()
