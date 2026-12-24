import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from api.app.core.database import get_session
from api.app.main import app
from api.tests.conftest import fill_fields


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


def move(client, session_id, step_id, state, reason=None):
    return client.post(
        f"/task-sessions/{session_id}/steps/{step_id}/move",
        json={"state": state, "reason": reason},
    )


def test_new_session_starts_as_created_with_every_step_pending(new_session):
    assert new_session["status"] == "created"
    assert new_session["started_at"] is None
    assert new_session["current_step_id"] == "step_1"
    assert [s["state"] for s in new_session["steps"]] == ["pending"] * 4
    assert new_session["progress"] == {
        "captured": 0,
        "total": 4,
        "mandatory_pending": 3,
    }


def test_later_steps_are_locked_until_earlier_ones_are_done(new_session):
    by_id = {s["step_id"]: s for s in new_session["steps"]}
    assert by_id["step_1"]["locked"] is False
    assert by_id["step_2"]["locked_by"] == ["step_1"]
    assert by_id["step_3"]["locked"] is True
    assert by_id["step_4"]["mandatory"] is False


def test_cannot_start_a_locked_step(client, new_session):
    response = move(client, new_session["id"], "step_2", "active")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "step_locked"


def test_walking_through_the_checklist(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    assert move(client, sid, "step_1", "active").status_code == 200
    after_start = client.get(f"/task-sessions/{sid}").json()
    assert after_start["status"] == "in_progress"
    assert after_start["started_at"] is not None
    assert after_start["current_step_id"] == "step_1"

    assert move(client, sid, "step_1", "captured").status_code == 200
    for step in ("step_2", "step_3"):
        assert move(client, sid, step, "active").status_code == 200
        done = move(client, sid, step, "captured")
        assert done.status_code == 200

    final = done.json()
    assert final["status"] == "ready_for_review"
    assert final["current_step_id"] is None
    assert final["progress"]["captured"] == 3


def test_only_one_step_can_be_active(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_1", "active")
    response = move(client, sid, "step_4", "active")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "another_step_active"


def test_illegal_move_is_refused(client, new_session):
    response = move(client, new_session["id"], "step_1", "captured")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "illegal_transition"


def test_mandatory_step_cannot_be_skipped(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_1", "active")
    response = move(client, sid, "step_1", "skipped_with_reason", "no time")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "mandatory_step_cannot_skip"


def test_optional_step_can_be_skipped_but_needs_a_reason(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_4", "active")

    no_reason = move(client, sid, "step_4", "skipped_with_reason")
    assert no_reason.status_code == 422
    assert no_reason.json()["detail"]["code"] == "reason_required"

    ok = move(client, sid, "step_4", "skipped_with_reason", "customer not home")
    assert ok.status_code == 200
    step_4 = next(s for s in ok.json()["steps"] if s["step_id"] == "step_4")
    assert step_4["reason"] == "customer not home"


def test_a_step_that_needs_attention_blocks_the_session(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_1", "active")
    response = move(client, sid, "step_1", "needs_attention")
    assert response.json()["status"] == "blocked"


def test_unknown_step_and_unknown_state(client, new_session):
    sid = new_session["id"]
    assert move(client, sid, "step_99", "active").status_code == 404
    assert move(client, sid, "step_1", "flying").status_code == 422
    assert move(client, 9999, "step_1", "active").status_code == 404


def test_timeline_records_each_change(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    move(client, sid, "step_1", "active")
    move(client, sid, "step_1", "captured")

    timeline = client.get(f"/task-sessions/{sid}/timeline").json()
    timeline = [
        e for e in timeline if e["event_type"] in ("session_created", "step_moved")
    ]
    assert [entry["event_type"] for entry in timeline] == [
        "session_created",
        "step_moved",
        "step_moved",
    ]
    assert timeline[-1]["description"] == "step_1: active -> captured"


def test_refused_move_changes_nothing(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_2", "active")  # locked, refused
    timeline = client.get(f"/task-sessions/{sid}/timeline").json()
    assert len(timeline) == 1
    assert client.get(f"/task-sessions/{sid}").json()["status"] == "created"


def finish_all_mandatory_steps(client, sid):
    for step in ("step_1", "step_2", "step_3"):
        move(client, sid, step, "active")
        move(client, sid, step, "captured")


def test_cannot_submit_while_mandatory_steps_are_pending(client, new_session):
    response = client.post(f"/task-sessions/{new_session['id']}/submit")
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "mandatory_pending"
    assert detail["details"]["steps"] == ["step_1", "step_2", "step_3"]


def test_cannot_submit_with_a_step_that_needs_attention(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_1", "active")
    move(client, sid, "step_1", "needs_attention")
    response = client.post(f"/task-sessions/{sid}/submit")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "mandatory_pending"


def test_submit_closes_the_session(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    finish_all_mandatory_steps(client, sid)

    response = client.post(f"/task-sessions/{sid}/submit")
    assert response.status_code == 200
    assert response.json()["status"] == "submitted"
    assert response.json()["completed_at"] is not None

    # after submit nothing can change and it cannot be submitted twice
    assert (
        move(client, sid, "step_4", "active").json()["detail"]["code"]
        == "session_closed"
    )
    assert client.post(f"/task-sessions/{sid}/submit").status_code == 409

    events = [
        e["event_type"] for e in client.get(f"/task-sessions/{sid}/timeline").json()
    ]
    assert events[-1] == "session_submitted"


def test_steps_carry_their_instruction_and_evidence_types(new_session):
    first = new_session["steps"][0]
    assert first["instruction"] == "Inspect the equipment physically"
    assert first["required_evidence_types"] == ["photo"]


def test_the_audit_chain_stays_valid_through_a_whole_session(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    for step in ("step_1", "step_2", "step_3"):
        move(client, sid, step, "active")
        move(client, sid, step, "captured")
    client.post(f"/task-sessions/{sid}/submit")

    result = client.get(f"/task-sessions/{sid}/audit/verify").json()
    assert result == {"valid": True, "entries": 14, "broken_at": None}

    timeline = client.get(f"/task-sessions/{sid}/timeline").json()
    assert timeline[0]["actor"] == f"worker:{new_session['worker_id']}"
    assert len(timeline[0]["entry_hash"]) == 64


def test_verify_unknown_session_is_404(client):
    assert client.get("/task-sessions/9999/audit/verify").status_code == 404


def test_a_step_needs_its_fields_before_capture(client, new_session):
    sid = new_session["id"]
    move(client, sid, "step_1", "active")
    response = move(client, sid, "step_1", "captured")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "evidence_incomplete"


def test_a_reviewer_can_read_but_not_change(client, new_session):
    sid = new_session["id"]
    reviewer = {"X-Actor-Role": "reviewer"}
    assert client.get(f"/task-sessions/{sid}", headers=reviewer).status_code == 200
    response = client.post(
        f"/task-sessions/{sid}/steps/step_1/move",
        json={"state": "active"},
        headers=reviewer,
    )
    assert response.status_code == 403
