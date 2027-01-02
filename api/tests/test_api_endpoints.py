def test_health_and_version(client):
    assert client.get("/health").json() == {"status": "healthy"}
    assert client.get("/version").json() == {"version": "1.0.0"}


def test_registration_creates_worker_account_and_session(client):
    response = client.post(
        "/auth/register",
        json={
            "name": "Ravi",
            "phone": "9876543210",
            "password": "a strong worker password",
        },
    )
    assert response.status_code == 201
    account = response.json()
    assert account["name"] == "Ravi"
    assert account["role"] == "worker"
    assert account["is_demo"] is False
    assert "httponly" in response.headers["set-cookie"].lower()
    assert client.get("/auth/me").json()["id"] == account["id"]
    assert client.get("/task-packs/").json() == []
    assert client.get("/task-sessions/worker/1").status_code == 404


def test_worker_cannot_promote_or_deactivate_an_account(client):
    response = client.patch("/workers/1", json={"role": "reviewer"})
    assert response.status_code == 403
    response = client.delete("/workers/1")
    assert response.status_code == 403


def test_demo_task_pack_api(client):
    response = client.post("/task-packs/load")
    assert response.status_code == 200
    assert response.json()["count"] == 3
    packs = client.get("/task-packs/")
    assert packs.status_code == 200
    assert len(packs.json()) == 3


def test_new_worker_cannot_load_demo_task_packs(client):
    response = client.post(
        "/auth/register",
        json={
            "name": "Mina",
            "phone": "9876543211",
            "password": "another strong password",
        },
    )
    assert response.status_code == 201
    assert client.post("/task-packs/load").status_code == 403


def test_task_session_api(client):
    worker = client.get("/auth/me").json()
    client.post("/task-packs/load")
    pack = client.get("/task-packs/").json()[0]
    response = client.post(
        "/task-sessions/",
        json={
            "worker_id": worker["id"],
            "pack_id": pack["pack_id"],
            "version": pack["version"],
        },
    )
    assert response.status_code == 200
    session_id = response.json()["id"]
    assert client.get(f"/task-sessions/{session_id}").status_code == 200
    assert [
        row["id"] for row in client.get(f"/task-sessions/worker/{worker['id']}").json()
    ] == [session_id]


def test_task_upload_session_starts_empty_account_workflow(client):
    response = client.post(
        "/auth/register",
        json={
            "name": "Tara",
            "phone": "9876543212",
            "password": "third strong password",
        },
    )
    assert response.status_code == 201
    started = client.post("/task-packs/start-upload")
    assert started.status_code == 200
    detail = client.get(f"/task-sessions/{started.json()['id']}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "created"


def test_invalid_task_session_owner_is_forbidden(client):
    response = client.post(
        "/task-sessions/",
        json={"worker_id": 9999, "pack_id": "UNKNOWN_PACK", "version": 1},
    )
    assert response.status_code == 403
