"""The Phase 6 gaps: two readings, conflicting status, re-run on save, resolutions."""

import json

import pytest
from pydantic import ValidationError
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.main import app
from api.app.models import Evidence
from api.app.schemas.task_pack import TaskPackSchema
from api.app.services import detectors


def put(client, sid, value, **extra):
    response = client.put(
        f"/task-sessions/{sid}/fields/voltage",
        json={"value": value, "source_type": "manual"} | extra,
    )
    assert response.status_code == 200, response.text
    return response.json()


def report(client, sid):
    return client.get(f"/task-sessions/{sid}/validation").json()


def logged(client, sid, event):
    rows = client.get(f"/task-sessions/{sid}/timeline").json()
    return [r["description"] for r in rows if r["event_type"] == event]


def sides(client, sid):
    return [
        side["value"]
        for item in report(client, sid)["contradictions"]
        for side in item["sides"]
    ]


def test_two_readings_are_a_conflict_until_settled(client, new_session):
    sid = new_session["id"]
    put(client, sid, 230)
    assert put(client, sid, 245)["status"] == "conflicting"
    assert sorted(sides(client, sid)) == ["230", "245"]

    response = client.post(
        f"/task-sessions/{sid}/contradictions/voltage/resolve",
        json={"value": "230", "reason": "meter re-read"},
    )
    assert response.status_code == 200, response.text
    assert sides(client, sid) == []
    history = client.get(f"/task-sessions/{sid}/fields/voltage/history").json()
    assert [row["value"] for row in history] == ["230", "245", "230"]
    assert history[0]["status"] == "confirmed"


def test_the_same_reading_twice_is_not_a_conflict(client, new_session):
    sid = new_session["id"]
    put(client, sid, 230)
    assert put(client, sid, "230.0")["status"] == "confirmed"


def test_saying_that_was_wrong_is_not_a_conflict(client, new_session):
    sid = new_session["id"]
    put(client, sid, 230)
    put(client, sid, 245, source_ref="correction")
    assert sides(client, sid) == []


def test_rules_and_calculations_are_logged_on_save(client, new_session):
    sid = new_session["id"]
    put(client, sid, 180)
    assert logged(client, sid, "rule_result") == ["voltage_range: fail"]
    [entry] = logged(client, sid, "calculation_result")
    assert "[v=180] -> 50.0" in entry

    client.put(
        f"/task-sessions/{sid}/fields/equipment_id",
        json={"value": "PX-1", "source_type": "manual"},
    )
    assert len(logged(client, sid, "calculation_result")) == 1  # not run again


def test_a_rule_is_described_in_plain_words(client, new_session):
    [rule] = report(client, new_session["id"])["rules"]
    assert rule["description"]
    assert rule["inputs"][0]["field_id"] == "voltage"


def add_evidence(sid, **values):
    source = app.dependency_overrides[get_session]()
    db: Session = next(source)
    db.add(Evidence(task_session_id=sid, step_id="step_1", **values))
    db.commit()
    source.close()


def test_a_note_and_a_photo_that_differ_can_be_settled(client, new_session):
    sid = new_session["id"]
    add_evidence(sid, type="note", capture_method="typed", content="no leak here")
    add_evidence(
        sid,
        type="photo",
        capture_method="camera",
        description=json.dumps({"description": "a leak under the pump"}),
    )
    [item] = report(client, sid)["observations"]
    url = f"/task-sessions/{sid}/observation-conflicts/resolve"
    body = {"key": item["key"], "keep": "said", "reason": "it was water"}
    assert client.post(url, json=body | {"reason": ""}).status_code == 422
    assert client.post(url, json=body).status_code == 200
    assert report(client, sid)["observations"] == []


def test_dates_written_differently_agree():
    assert detectors.same_value("date", "12/03/2026", "2026-03-12")


def test_clear_picture_text_is_suggested_before_voice():
    found = [
        {"value": "230", "evidence_ids": [1], "sources": ["voice"]},
        {"value": "245", "evidence_ids": [2], "sources": ["rule"], "confidence": 0.95},
    ]
    detectors.suggest(found, {1: "audio", 2: "photo"})
    assert [side["suggested"] for side in found] == [False, True]


@pytest.mark.parametrize(
    "extra",
    [
        {"validation_rules": [{"id": "r", "operator": "required", "field": "nope"}]},
        {"validation_rules": [{"id": "r", "operator": "rnage", "field": "a"}]},
        {"calculations": [{"id": "c", "inputs": {"v": "nope"}, "formula": "v"}]},
    ],
)
def test_a_pack_with_a_broken_rule_is_refused(extra):
    pack = {
        "pack_id": "p",
        "version": 1,
        "title": "P",
        "steps": [{"id": "s", "instruction": "Do", "field_ids": ["a"]}],
        "fields": [{"id": "a", "label": "A", "type": "text"}],
    }
    with pytest.raises(ValidationError):
        TaskPackSchema(**(pack | extra))
