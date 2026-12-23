import pytest
from sqlmodel import Session, SQLModel, create_engine

from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import get_all_task_packs, register_task_pack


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

    saved_service_pack = next(
        pack for pack in saved_packs if pack.pack_id == "SERVICE_VISIT_001"
    )

    import json

    definition = json.loads(saved_service_pack.definition_json)

    assert len(definition["supplied_assets"]) == 2
    assert len(definition["terminology"]) == 3
    assert definition["terminology"][0]["translations"]["hi"] == "वोल्टेज"


def test_duplicate_pack_updates_existing_record(session):
    task_packs = load_all_task_packs()

    pack = task_packs[0]

    first = register_task_pack(pack, session)
    second = register_task_pack(pack, session)

    assert first.id == second.id

    saved_packs = get_all_task_packs(session)

    assert len(saved_packs) == 1
