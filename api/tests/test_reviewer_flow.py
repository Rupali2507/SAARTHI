import pytest


def register(client, name, phone):
    client.cookies.clear()
    response = client.post(
        "/auth/register",
        json={"name": name, "phone": phone, "password": "a-long-password-1"},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"], dict(client.cookies)


@pytest.fixture
def people(client):
    """(worker id, sign in as worker, sign in as reviewer)."""
    from api.app.core.database import get_session
    from api.app.main import app
    from api.app.models import Worker

    reviewer_id, reviewer = register(client, "Rev", "9000000001")
    db = next(app.dependency_overrides[get_session]())
    account = db.get(Worker, reviewer_id)
    account.role = "reviewer"
    db.add(account)
    db.commit()
    worker_id, worker = register(client, "Asha", "9000000002")

    def use(cookies):
        client.cookies.clear()
        client.cookies.update(cookies)

    return worker_id, lambda: use(worker), lambda: use(reviewer)


def test_assign_work_submit_and_review(client, people):
    worker_id, as_worker, as_reviewer = people
    as_worker()
    assert client.get("/task-packs/").json() == []
    assert client.post("/task-packs/start-upload").status_code == 403
    assert client.get(f"/reviewer/workers/{worker_id}").status_code == 403

    as_reviewer()
    profile = client.get(f"/reviewer/workers/{worker_id}").json()
    assert profile["assigned"] == [] and profile["sessions"] == []
    issued = client.post(
        f"/reviewer/workers/{worker_id}/tasklist",
        data={"text": "1. Look at the meter\n2. Close the cover"},
    )
    assert issued.status_code == 201, issued.text

    as_worker()
    [pack] = client.get("/task-packs/").json()
    session = client.post(
        "/task-sessions/",
        json={"worker_id": worker_id, "pack_id": pack["pack_id"], "version": 1},
    ).json()
    url = f"/task-sessions/{session['id']}"
    for step in client.get(url).json()["steps"]:
        for state in ("active", "captured"):
            moved = client.post(
                f"{url}/steps/{step['step_id']}/move", json={"state": state}
            )
            assert moved.status_code == 200, moved.text
    assert client.post(f"{url}/submit").status_code == 200

    as_reviewer()
    review = f"/reviewer/sessions/{session['id']}/review"
    assert client.get(f"{url}/audit/verify").json()["valid"] is True
    assert client.post(review, json={"decision": "needs_changes"}).status_code == 422
    sent = client.post(
        review, json={"decision": "needs_changes", "comment": "Retake the reading"}
    )
    assert sent.status_code == 200, sent.text

    as_worker()
    assert client.get(url).json()["status"] == "in_progress"
    assert client.get(f"{url}/review").json()["comment"] == "Retake the reading"
    assert client.post(review, json={"decision": "accepted"}).status_code == 403
