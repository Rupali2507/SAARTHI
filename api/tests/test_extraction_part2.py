import json

import pytest
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.main import app
from api.app.models import Evidence
from api.app.services import extractors, llm

VOLTAGE = {"id": "voltage", "label": "Measured voltage", "type": "number", "unit": "V"}
SERIAL = {"id": "equipment_id", "label": "Equipment ID", "type": "text"}


@pytest.mark.parametrize(
    "field, value, quote, source",
    [
        (VOLTAGE, "23", "23", "it shows 230 V"),
        (VOLTAGE, "230", "230", "it shows 230.5 V"),
        (VOLTAGE, "230", "230", "rated 230VA"),
        (VOLTAGE, "5", "5 bar", "5 bar"),
        (SERIAL, "PX-40", "PX-40", "label PX-4081"),
        (SERIAL, "PX-99", "label PX-4081", "label PX-4081"),
    ],
)
def test_the_guard_refuses_cut_off_or_invented_values(field, value, quote, source):
    assert not extractors.supported(field, value, quote, source)


def test_the_guard_accepts_a_unit_written_against_the_number():
    assert extractors.supported(VOLTAGE, "230", "230", "reads 230V now")


def test_the_time_points_at_the_words_that_say_the_value():
    text = "the voltage is two hundred thirty volts"
    words = [
        {"word": word, "start": i, "end": i + 0.5}
        for i, word in enumerate(text.split())
    ]
    where = extractors.spoken_at(VOLTAGE, "230", text, words, 0, len(text))
    assert where == {"start_s": 3, "end_s": 5.5}


def note(client, sid, text):
    url = f"/task-sessions/{sid}/evidence"
    return client.post(url, json={"content": text}).json()


def extract(client, sid):
    response = client.post(f"/task-sessions/{sid}/extract")
    assert response.status_code == 200, response.text
    return response.json()


def fake_model(monkeypatch, *items):
    class Reply:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            content = json.dumps({"candidates": list(items)})
            return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setattr(llm, "_post", lambda payload: Reply())


def proposal(value, quote, field="equipment_id", source=0):
    return {"source": source, "field_id": field, "value": value, "quote": quote}


def test_only_a_quoted_model_value_is_kept(client, new_session, monkeypatch):
    sid = new_session["id"]
    note(client, sid, "equipment ID PX-4081 on the plate")
    fake_model(
        monkeypatch,
        proposal("PX-4081", "equipment ID PX-4081"),
        proposal("PX-9999", "equipment ID PX-9999"),  # invented quote
        proposal("PX-40", "equipment ID PX-40"),  # cut off
        proposal("good", "on the plate", field="condition"),  # not in the quote
        proposal("PX-4081", "PX-4081", source=7),  # no such source
        proposal("x", "plate", field="colour"),  # no such field
    )
    first = extract(client, sid)
    assert [(c["value"], c["extractor"]) for c in first] == [("PX-4081", "llm")]
    assert len(extract(client, sid)) == 1  # running again adds nothing


def test_a_failing_model_leaves_the_rules_working(client, new_session, monkeypatch):
    sid = new_session["id"]
    note(client, sid, "voltage 230 V")

    def broken(payload):
        raise ValueError("no answer")

    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setattr(llm, "_post", broken)
    assert [c["extractor"] for c in extract(client, sid)] == ["rule"]


def test_a_marked_box_gives_a_value_without_naming_the_field(client, new_session):
    sid = new_session["id"]
    lines = [
        {"text": "PX-4081", "confidence": 0.9, "readable": True,
         "box": [0.1, 0.1, 0.2, 0.05]},
        {"text": "other words", "confidence": 0.9, "readable": True,
         "box": [0.6, 0.8, 0.2, 0.05]},
    ]  # fmt: skip
    db = next(app.dependency_overrides[get_session]())
    with Session(db.get_bind()) as session:
        photo = Evidence(
            task_session_id=sid,
            type="photo",
            capture_method="camera",
            file_path="unused.jpg",
            quality=json.dumps({"passed": True}),
            ocr=json.dumps({"pages": [{"page": 1, "lines": lines}]}),
        )
        session.add(photo)
        session.commit()
        photo_id = photo.id
    box = {"field_id": "equipment_id", "left": 0.05, "top": 0.05,
           "width": 0.4, "height": 0.2}  # fmt: skip
    url = f"/task-sessions/{sid}/evidence/{photo_id}/regions"
    assert client.post(url, json=box).status_code == 201

    found = extract(client, sid)
    assert [(c["value"], c["extractor"]) for c in found] == [("PX-4081", "region")]
    assert found[0]["locator"]["region_id"]
