"""Stored checks, pack-supplied assets, blurring and the audit step id."""

import json

import pytest

from api.app.services import audio_service, pack_assets
from api.app.services.task_pack_loader import PACKS_DIR as REAL_PACKS
from api.tests.conftest import make_current_reviewer
from api.tests.test_photo_upload import picture, upload

BOX = {"left": 0.1, "top": 0.1, "width": 0.3, "height": 0.3}


def evidence(client, sid):
    return client.get(f"/task-sessions/{sid}/evidence").json()


def blur(client, sid, evidence_id, **headers):
    url = f"/task-sessions/{sid}/evidence/{evidence_id}/blur"
    return client.post(url, json={"boxes": [BOX]}, headers=headers)


def test_every_check_stores_value_threshold_and_result(client, new_session):
    photo = upload(client, new_session["id"], picture(blur=8)).json()
    checks = {c["name"]: c for c in photo["quality"]["checks"]}
    assert set(checks) >= {"too_small", "too_blurry", "too_dark", "glare"}
    assert checks["too_blurry"]["passed"] is False
    assert checks["too_blurry"]["value"] < checks["too_blurry"]["threshold"]


def test_blurring_replaces_the_photo_and_deletes_the_original(client, new_session):
    sid = new_session["id"]
    old = upload(client, sid, picture()).json()
    before = set(audio_service.UPLOAD_DIR.iterdir())

    response = blur(client, sid, old["id"])
    assert response.status_code == 201, response.text
    new = response.json()
    assert new["supersedes_id"] == old["id"]
    assert new["sha256"] != old["sha256"]
    assert client.get(f"/evidence/{old['id']}/file").status_code == 404
    assert client.get(f"/evidence/{new['id']}/file").status_code == 200
    assert not before & set(audio_service.UPLOAD_DIR.iterdir())
    assert blur(client, sid, old["id"]).json()["detail"]["code"] == "replaced"
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


def test_a_reviewer_cannot_blur(client, new_session):
    sid = new_session["id"]
    photo = upload(client, sid, picture()).json()
    make_current_reviewer(client)
    response = blur(client, sid, photo["id"], **{"X-Actor-Role": "reviewer"})
    assert response.status_code == 403


@pytest.fixture
def supplied(monkeypatch, tmp_path):
    """A packs folder that holds the reference photo only, not the job card."""
    folder = tmp_path / "packs" / "assets" / "service_visit"
    folder.mkdir(parents=True)
    (folder / "equipment_reference.jpg").write_bytes(picture(seed=9))
    monkeypatch.setattr(pack_assets, "PACKS_DIR", tmp_path / "packs")


def test_pack_assets_are_attached_as_supplied(supplied, client, new_session):
    sid = new_session["id"]
    rows = evidence(client, sid)
    assert [(r["type"], r["capture_method"], r["step_id"]) for r in rows] == [
        ("photo", "pack", "step_1")
    ]
    assert rows[0]["source_ref"] == "pack:asset_2"

    # The job card file is absent here, and that did not stop the session.
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]
    assert blur(client, sid, rows[0]["id"]).status_code == 422


def test_a_supplied_photo_cannot_be_sent_back_as_your_own(
    supplied, client, new_session
):
    response = upload(client, new_session["id"], picture(seed=9))
    assert response.json()["detail"]["code"] == "duplicate_file"


def test_a_supplied_photo_does_not_count_for_the_step(client, monkeypatch, tmp_path):
    """Equipment check needs a nameplate photo; a pack photo must not satisfy it."""
    pack = json.loads((REAL_PACKS / "sample_equipment_check.json").read_text("utf-8"))
    pack["version"] = 99
    pack["supplied_assets"] = [
        {"id": "ref", "type": "photo", "file_path": "ref.jpg", "step_id": "step_1"}
    ]
    packs = tmp_path / "packs"
    packs.mkdir()
    (packs / "ref.jpg").write_bytes(picture(seed=4))
    monkeypatch.setattr(pack_assets, "PACKS_DIR", packs)

    from api.app.core.database import get_session
    from api.app.main import app
    from api.app.schemas.task_pack import TaskPackSchema
    from api.app.services.task_pack_service import register_task_pack

    db = next(app.dependency_overrides[get_session]())
    saved_pack = register_task_pack(TaskPackSchema.model_validate(pack), db)
    from api.app.services.task_pack_service import assign_task_pack

    worker = client.get("/auth/me").json()
    assign_task_pack(worker["id"], saved_pack.id, db)
    session = client.post(
        "/task-sessions/",
        json={
            "worker_id": worker["id"],
            "pack_id": "EQUIPMENT_CHECK_001",
            "version": 99,
        },
    ).json()
    assert len(evidence(client, session["id"])) == 1
    assert session["steps"][0]["photos"][0]["have"] == 0


def test_step_changes_are_logged_against_their_step(client, new_session):
    sid = new_session["id"]
    url = f"/task-sessions/{sid}/steps/step_1/move"
    client.post(url, json={"state": "active"})
    events = client.get(f"/task-sessions/{sid}/timeline?step_id=step_1").json()
    assert any(e["event_type"] == "step_moved" for e in events)
