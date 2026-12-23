import pytest

from sqlmodel import SQLModel, Session, create_engine

from api.app.models import TaskPack
from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import (
    register_task_pack,
    get_all_task_packs
)


@pytest.fixture
def session():
    engine = create_engine("sqlite://")

    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


def test_register_task_packs(session):
    task_packs = load_all_task_packs()

    for pack in task_packs:
        register_task_pack(pack, session)

    saved_packs = get_all_task_packs(session)

    assert len(saved_packs) == 2


def test_duplicate_pack_updates_existing_record(session):
    task_packs = load_all_task_packs()

    pack = task_packs[0]

    first = register_task_pack(pack, session)
    second = register_task_pack(pack, session)

    assert first.id == second.id

    saved_packs = get_all_task_packs(session)

    assert len(saved_packs) == 1