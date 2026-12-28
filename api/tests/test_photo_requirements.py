import json

import pytest
from sqlmodel import select

from api.app.core.database import get_session
from api.app.main import app
from api.app.models import TaskPack
from api.app.services import photo_rules
from api.tests.conftest import fill_fields, make_current_reviewer
from api.tests.test_photo_upload import picture, temp_uploads, upload  # noqa: F401


def ask_for_photos(client, requirements):
    """Make step_1 of the saved SERVICE_VISIT_001 pack ask for these photos."""
    db = next(app.dependency_overrides[get_session]())
    pack = db.exec(
        select(TaskPack).where(TaskPack.pack_id == "SERVICE_VISIT_001")
    ).first()
    definition = json.loads(pack.definition_json)
    definition["steps"][0]["photo_requirements"] = requirements
    pack.definition_json = json.dumps(definition)
    db.add(pack)
    db.commit()


def photo(client, sid, seed, subject=None, **options):
    response = client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": ("p.jpg", picture(seed=seed, **options), "image/jpeg")},
        data={"step_id": "step_1"} | ({"subject": subject} if subject else {}),
    )
    assert response.status_code == 201, response.text
    return response.json()


def try_capture(client, sid):
    client.post(f"/task-sessions/{sid}/steps/step_1/move", json={"state": "active"})
    return client.post(
        f"/task-sessions/{sid}/steps/step_1/move", json={"state": "captured"}
    )


def step_1(client, sid):
    return client.get(f"/task-sessions/{sid}").json()["steps"][0]


NAMEPLATE = {"subject": "nameplate", "count": 2, "hint": "Frame the whole plate"}


def test_the_rules_count_tagged_and_untagged_photos():
    needs = [{"subject": "nameplate", "count": 2}, {"subject": "gauge", "count": 1}]
    result = photo_rules.progress(
        needs, [{"subject": "gauge"}, {"subject": None}], set()
    )
    assert [(r["subject"], r["have"], r["met"]) for r in result] == [
        ("nameplate", 1, False),  # the untagged photo went here, in pack order
        ("gauge", 1, True),
    ]
    assert photo_rules.gaps(result) == ["nameplate (1 of 2)"]


def test_a_waiver_meets_the_requirement_without_photos():
    result = photo_rules.progress([{"subject": "gauge"}], [], {"gauge"})
    assert result[0]["waived"] and result[0]["met"] and result[0]["have"] == 0


def test_the_step_shows_what_it_still_needs(client, new_session):
    ask_for_photos(client, [NAMEPLATE])
    [entry] = step_1(client, new_session["id"])["photos"]
    assert (entry["subject"], entry["need"], entry["have"], entry["met"]) == (
        "nameplate",
        2,
        0,
        False,
    )
    assert entry["hint"] == "Frame the whole plate"


def test_a_step_cannot_be_completed_without_its_photos(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [NAMEPLATE])
    fill_fields(client, sid)
    refused = try_capture(client, sid)
    assert refused.status_code == 409
    body = refused.json()["detail"]
    assert body["code"] == "evidence_incomplete"
    assert body["details"]["missing_photos"] == ["nameplate (0 of 2)"]

    photo(client, sid, seed=1)
    assert try_capture(client, sid).status_code == 409  # one of two is not enough
    photo(client, sid, seed=2)
    assert try_capture(client, sid).status_code == 200


def test_a_rejected_photo_does_not_count(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [{"subject": "nameplate", "count": 1}])
    photo(client, sid, seed=1, blur=8)
    assert step_1(client, sid)["photos"][0]["have"] == 0


def test_a_step_without_requirements_is_not_affected(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    assert step_1(client, sid)["photos"] == []
    assert try_capture(client, sid).status_code == 200


def test_cannot_capture_with_a_reason_meets_the_requirement(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [NAMEPLATE])
    fill_fields(client, sid)
    photo(client, sid, seed=1, blur=8)  # one failed attempt

    url = f"/task-sessions/{sid}/steps/step_1/photo-exception"
    assert client.post(url, json={"reason": "no"}).status_code == 422
    done = client.post(url, json={"reason": "Plate is painted over"})
    assert done.status_code == 201, done.text
    assert done.json()["type"] == "exception"
    assert done.json()["subject"] == "nameplate"

    assert step_1(client, sid)["photos"][0]["waived"] is True
    assert try_capture(client, sid).status_code == 200
    assert client.post(url, json={"reason": "Plate is painted over"}).status_code == 409

    kinds = [
        e["event_type"] for e in client.get(f"/task-sessions/{sid}/timeline").json()
    ]
    assert "photo_unavailable" in kinds
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


def test_the_exception_must_name_a_real_photo(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [{"subject": "nameplate"}, {"subject": "gauge"}])
    url = f"/task-sessions/{sid}/steps/step_1/photo-exception"
    assert (
        client.post(url, json={"reason": "Not reachable"}).status_code == 422
    )  # which one?
    assert (
        client.post(
            url, json={"reason": "Not reachable", "subject": "door"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            url, json={"reason": "Not reachable", "subject": "gauge"}
        ).status_code
        == 201
    )

    no_photos = f"/task-sessions/{sid}/steps/step_2/photo-exception"
    assert client.post(no_photos, json={"reason": "Not reachable"}).status_code == 422


def test_a_photo_must_name_a_subject_the_step_asks_for(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [{"subject": "nameplate"}])
    response = client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": ("p.jpg", picture(seed=3), "image/jpeg")},
        data={"step_id": "step_1", "subject": "door"},
    )
    assert response.status_code == 422
    assert photo(client, sid, seed=3, subject="nameplate")["subject"] == "nameplate"


def test_reviewers_cannot_report_a_missing_photo(client, new_session):
    sid = new_session["id"]
    ask_for_photos(client, [{"subject": "nameplate"}])
    make_current_reviewer(client)
    response = client.post(
        f"/task-sessions/{sid}/steps/step_1/photo-exception",
        json={"reason": "Plate is painted over"},
        headers={"X-Actor-Role": "reviewer"},
    )
    assert response.status_code == 403


def test_duplicate_subjects_in_a_pack_are_refused():
    from api.app.schemas.task_pack import TaskStep

    with pytest.raises(ValueError, match="twice"):
        TaskStep(
            id="s",
            instruction="x",
            photo_requirements=[{"subject": "a"}, {"subject": "a"}],
        )
