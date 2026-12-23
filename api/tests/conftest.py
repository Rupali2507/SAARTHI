import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from api.app.core.database import get_session
from api.app.main import app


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
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def new_session(client):
    """Start a SERVICE_VISIT_001 session (step_2 needs step_1, step_3 needs step_2)."""
    worker = client.post(
        "/workers/", json={"name": "Asha", "phone": "9876500000"}
    ).json()
    client.post("/task-packs/load")
    response = client.post(
        "/task-sessions/",
        json={"worker_id": worker["id"], "pack_id": "SERVICE_VISIT_001", "version": 1},
    )
    return response.json()
