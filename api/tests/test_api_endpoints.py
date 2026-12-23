import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from api.app.core.database import get_session
from api.app.main import app


@pytest.fixture
def client(monkeypatch):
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
    monkeypatch.setattr("api.app.main.create_db_and_tables", lambda: None)
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    engine.dispose()


def test_health_and_version(client):
    assert client.get("/health").json() == {"status": "healthy"}
    assert client.get("/version").json() == {"version": "1.0.0"}


def test_worker_api(client):
    response = client.post(
        "/workers/",
        json={
            "name": "Test Worker",
            "phone": "9876543210",
            "role": "worker",
        },
    )

    assert response.status_code == 200
    worker_id = response.json()["id"]

    workers = client.get("/workers/")
    assert workers.status_code == 200
    assert any(worker["id"] == worker_id for worker in workers.json())

    updated = client.patch(
        f"/workers/{worker_id}",
        json={"name": "Updated Worker"},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Worker"

    deleted = client.delete(f"/workers/{worker_id}")
    assert deleted.status_code == 200


def test_task_pack_api(client):
    response = client.post("/task-packs/load")

    assert response.status_code == 200
    assert response.json()["count"] == 2

    packs = client.get("/task-packs/")
    assert packs.status_code == 200
    assert len(packs.json()) == 2


def test_task_session_api(client):
    worker_response = client.post(
        "/workers/",
        json={
            "name": "Session Worker",
            "phone": "9876543211",
        },
    )
    worker_id = worker_response.json()["id"]

    client.post("/task-packs/load")

    packs = client.get("/task-packs/").json()
    pack = packs[0]

    session_response = client.post(
        "/task-sessions/",
        json={
            "worker_id": worker_id,
            "pack_id": pack["pack_id"],
            "version": pack["version"],
        },
    )

    assert session_response.status_code == 200
    session_id = session_response.json()["id"]

    retrieved = client.get(f"/task-sessions/{session_id}")
    assert retrieved.status_code == 200

    worker_sessions = client.get(f"/task-sessions/worker/{worker_id}")
    assert worker_sessions.status_code == 200
    assert len(worker_sessions.json()) == 1


def test_invalid_task_session(client):
    response = client.post(
        "/task-sessions/",
        json={
            "worker_id": 9999,
            "pack_id": "UNKNOWN_PACK",
            "version": 1,
        },
    )

    assert response.status_code == 404
