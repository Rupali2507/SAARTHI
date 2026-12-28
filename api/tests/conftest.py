import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from api.app.core.database import get_session
from api.app.main import app
from api.app.models import Worker
from api.app.services import audio_service, llm, pack_assets, task_pack_loader


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Tests never call a real model, even if a key is set on this computer."""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    llm._rephrased.clear()


@pytest.fixture(autouse=True)
def isolated_files(tmp_path, monkeypatch):
    """Tests never write into the real uploads folder or read the real pack assets."""
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(pack_assets, "PACKS_DIR", tmp_path / "packs")


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    def override_get_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app) as test_client:
        with Session(engine) as session:
            session.add(
                Worker(
                    id=1,
                    name="Demo Worker",
                    phone="9876500000",
                    is_demo=True,
                )
            )
            session.commit()
        test_client.post("/auth/demo")
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def new_session(client):
    """Start a SERVICE_VISIT_001 session (step_2 needs step_1, step_3 needs step_2)."""
    worker = client.get("/auth/me").json()
    client.post("/task-packs/load")
    response = client.post(
        "/task-sessions/",
        json={"worker_id": worker["id"], "pack_id": "SERVICE_VISIT_001", "version": 2},
    )
    return response.json()


def make_current_reviewer(client):
    """Promote the test account directly, as the provisioning CLI would."""
    worker_id = client.get("/auth/me").json()["id"]
    override = app.dependency_overrides[get_session]()
    db = next(override)
    worker = db.get(Worker, worker_id)
    worker.role = "reviewer"
    db.add(worker)
    db.commit()
    override.close()


def fill_fields(client, session_id):
    """Record every SERVICE_VISIT_001 field, so its steps can be captured."""
    for field_id, value in [
        ("equipment_id", "PUMP-17"),
        ("voltage", 230),
        ("condition", "Good"),
    ]:
        client.put(
            f"/task-sessions/{session_id}/fields/{field_id}",
            json={"value": value, "source_type": "manual"},
        )


@pytest.fixture(autouse=True)
def no_required_photos(monkeypatch):
    """Workflow tests walk the sample pack without taking photos."""
    load = task_pack_loader.load_task_pack

    def without_photos(path):
        pack = load(path)
        if pack.pack_id == "SERVICE_VISIT_001":
            for step in pack.steps:
                step.photo_requirements = []
        return pack

    monkeypatch.setattr(task_pack_loader, "load_task_pack", without_photos)
