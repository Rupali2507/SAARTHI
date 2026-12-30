import json

import pytest

from api.app.services import audio_service, llm, tasklist_llm, transcribe_service
from api.tests.test_audio_upload import recording, upload

LIST = """Pump service visit
First switch off the pump and confirm the lockout tag is on.
Then take a photo of the nameplate. Measure the supply voltage in volts and note it.
Optional: write any comment about the site."""

ANSWER = {
    "steps": [
        {
            "quote": "switch off the pump and confirm the lockout tag is on",
            "text": "Switch off the pump and confirm the lockout tag is on",
            "required": True,
            "photos": [],
            "values": [],
        },
        {
            "quote": "take a photo of the nameplate",
            "text": "Take a photo of the nameplate",
            "required": True,
            "photos": ["Nameplate"],
            "values": [],
        },
        {
            "quote": "Measure the supply voltage in volts",
            "text": "Measure the supply voltage",
            "required": True,
            "photos": [],
            "values": [{"label": "Supply voltage", "type": "number", "unit": "V"}],
        },
        {
            "quote": "write any comment about the site",
            "text": "Write any comment about the site",
            "required": False,
            "photos": [],
            "values": [],
        },
    ]
}


def model_says(monkeypatch, answer):
    monkeypatch.setenv("LLM_API_KEY", "test")
    body = answer if isinstance(answer, str) else json.dumps(answer)
    monkeypatch.setattr(llm, "_ask", lambda *args, **kwargs: body)


def test_the_models_reading_becomes_steps_fields_and_photos():
    pack = tasklist_llm.build_pack(ANSWER, LIST, "pump.txt")
    assert [s.mandatory for s in pack.steps] == [True, True, True, False]
    assert pack.steps[1].required_evidence_types == ["photo"]
    assert pack.steps[1].photo_requirements[0].subject == "Nameplate"
    [field] = pack.fields
    assert (field.type, field.unit) == ("number", "V")
    assert pack.steps[2].field_ids == [field.id]
    assert pack.title == "pump"


def test_a_step_that_is_not_in_the_list_is_dropped():
    invented = {
        "steps": ANSWER["steps"] + [{"quote": "weld the casing", "text": "Weld"}]
    }
    pack = tasklist_llm.build_pack(invented, LIST, "x")
    assert len(pack.steps) == 4


def test_an_answer_that_is_mostly_invented_is_refused():
    made_up = {
        "steps": [{"quote": f"made up step {n}", "text": "x" * 5} for n in range(5)]
        + [ANSWER["steps"][0]]
    }
    assert tasklist_llm.build_pack(made_up, LIST, "x") is None


@pytest.mark.parametrize("answer", [None, [], {}, {"steps": []}, {"steps": "no"}])
def test_nonsense_answers_give_nothing(answer):
    assert tasklist_llm.build_pack(answer, LIST, "x") is None


def test_odd_values_are_made_safe():
    row = dict(ANSWER["steps"][2])
    row["values"] = [
        {"label": "Voltage", "type": "banana", "unit": "V"},
        {"label": "Voltage", "type": "number", "unit": "a very long unit name"},
        {"label": "", "type": "number"},
    ]
    pack = tasklist_llm.build_pack({"steps": [row]}, LIST, "x")
    first, second = pack.fields
    assert (first.type, first.unit) == ("text", None)
    assert first.id != second.id and len(second.unit) <= 12


def upload_list(client, sid, text=LIST):
    return client.post(
        f"/task-sessions/{sid}/tasklist",
        files={"file": ("pump.txt", text, "text/plain")},
    )


def test_an_uploaded_list_is_read_by_the_model(client, new_session, monkeypatch):
    model_says(monkeypatch, ANSWER)
    response = upload_list(client, new_session["id"])
    assert response.status_code == 200, response.text
    assert len(response.json()["steps"]) == 4
    fields = client.get(f"/task-sessions/{new_session['id']}/fields").json()
    assert [f["label"] for f in fields] == ["Supply voltage"]
    timeline = client.get(f"/task-sessions/{new_session['id']}/timeline").json()
    assert any("read by model" in str(item) for item in timeline)


@pytest.mark.parametrize("answer", ["not json", {"steps": []}])
def test_a_bad_answer_falls_back_to_the_rules(client, new_session, monkeypatch, answer):
    model_says(monkeypatch, answer)
    response = upload_list(
        client, new_session["id"], "1. Check the lockout\n2. Record it"
    )
    assert [s["instruction"] for s in response.json()["steps"]] == [
        "Check the lockout",
        "Record it",
    ]


def test_a_failed_call_falls_back_to_the_rules(client, new_session, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setattr(llm, "_ask", lambda *args, **kwargs: None)
    response = upload_list(client, new_session["id"], "1. Check the lockout")
    assert response.status_code == 200


# What happens when a worker simply says what they did on a step with no values.
@pytest.fixture
def plain_list(client, new_session, monkeypatch, tmp_path):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    sid = new_session["id"]
    upload_list(
        client,
        sid,
        "1. Switch off the pump and confirm the lockout tag is on\n"
        "2. Take a photo of the nameplate",
    )
    return sid


def say(client, sid, monkeypatch, text, count):
    monkeypatch.setattr(
        transcribe_service, "run_whisper", lambda path, prompt=None: {"text": text}
    )
    evidence_id = upload(client, sid, recording() + bytes(count * 2)).json()["id"]
    response = client.post(
        f"/task-sessions/{sid}/messages/voice", json={"evidence_id": evidence_id}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_a_spoken_confirmation_is_read_back_then_finishes_the_step(
    client, plain_list, monkeypatch
):
    heard = say(
        client,
        plain_list,
        monkeypatch,
        "I switched off the pump and the lockout tag is on",
        1,
    )
    assert "cannot fill" not in heard["copilot_message"]["text"]
    assert heard["copilot_message"]["text"].endswith("Say yes or no.")
    assert heard["session"]["current_step_id"] == "step_1"

    done = client.post(
        f"/task-sessions/{plain_list}/messages", json={"text": "yes"}
    ).json()
    assert done["session"]["steps"][0]["state"] == "captured"
    assert done["session"]["current_step_id"] == "step_2"
    notes = client.get(f"/task-sessions/{plain_list}/evidence?step_id=step_1").json()
    assert [n["content"] for n in notes if n["type"] == "note"] == [
        "I switched off the pump and the lockout tag is on"
    ]


def test_saying_no_saves_nothing(client, plain_list, monkeypatch):
    say(client, plain_list, monkeypatch, "I switched it off", 2)
    reply = client.post(
        f"/task-sessions/{plain_list}/messages", json={"text": "no"}
    ).json()
    assert reply["session"]["current_step_id"] == "step_1"
    kept = client.get(f"/task-sessions/{plain_list}/evidence?step_id=step_1").json()
    assert [item["type"] for item in kept] == ["audio"]  # the clip stays, no note


def test_a_typed_confirmation_finishes_the_step(client, plain_list):
    reply = client.post(
        f"/task-sessions/{plain_list}/messages",
        json={"text": "pump is off, lockout tag is on"},
    ).json()
    assert reply["session"]["current_step_id"] == "step_2"


def test_a_step_that_needs_a_photo_says_so(client, plain_list):
    client.post(f"/task-sessions/{plain_list}/messages", json={"text": "done it"})
    reply = client.post(
        f"/task-sessions/{plain_list}/messages",
        json={"text": "I took the nameplate photo"},
    )
    assert reply.status_code == 201, reply.text
    assert "photo" in reply.json()["copilot_message"]["text"].lower()


def test_a_photo_step_gets_a_photo_slot_even_if_the_model_forgot():
    row = dict(ANSWER["steps"][1], photos=[])
    pack = tasklist_llm.build_pack({"steps": [row]}, LIST, "x")
    [step] = pack.steps
    assert step.required_evidence_types == ["photo"]
    assert step.photo_requirements[0].subject == "Task photo"
