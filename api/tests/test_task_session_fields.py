from api.tests.conftest import fill_fields


def move(client, session_id, step_id, state):
    return client.post(
        f"/task-sessions/{session_id}/steps/{step_id}/move",
        json={"state": state},
    )


def put_field(client, sid, field_id, value, source_type="manual", **extra):
    body = {"value": value, "source_type": source_type, **extra}
    return client.put(f"/task-sessions/{sid}/fields/{field_id}", json=body)


def test_fields_start_empty(client, new_session):
    fields = client.get(f"/task-sessions/{new_session['id']}/fields").json()
    assert [f["field_id"] for f in fields] == ["equipment_id", "voltage", "condition"]
    assert all(f["value"] is None for f in fields)
    assert fields[1]["unit"] == "V"


def test_save_a_field_with_its_source(client, new_session):
    sid = new_session["id"]
    response = put_field(client, sid, "voltage", 231.5, "voice", confidence=0.82)
    assert response.status_code == 200
    saved = response.json()
    assert saved["value"] == "231.5"
    assert saved["source_type"] == "voice"
    assert saved["confidence"] == 0.82

    fields = client.get(f"/task-sessions/{sid}/fields").json()
    assert fields[1]["value"] == "231.5"


def test_a_field_cannot_be_saved_without_a_source(client, new_session):
    response = client.put(
        f"/task-sessions/{new_session['id']}/fields/voltage", json={"value": "230"}
    )
    assert response.status_code == 422


def test_number_field_rejects_text(client, new_session):
    response = put_field(client, new_session["id"], "voltage", "about 230")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_value"


def test_empty_value_is_rejected(client, new_session):
    response = put_field(client, new_session["id"], "condition", "   ")
    assert response.status_code == 422


def test_unknown_field_is_404(client, new_session):
    assert put_field(client, new_session["id"], "colour", "red").status_code == 404


def test_saving_again_replaces_the_value_and_keeps_history_in_the_timeline(
    client, new_session
):
    sid = new_session["id"]
    put_field(client, sid, "voltage", 220)
    put_field(client, sid, "voltage", 225, "photo")

    fields = client.get(f"/task-sessions/{sid}/fields").json()
    assert fields[1]["value"] == "225"
    assert fields[1]["source_type"] == "photo"

    timeline = client.get(f"/task-sessions/{sid}/timeline").json()
    descriptions = [
        e["description"] for e in timeline if e["event_type"] == "field_set"
    ]
    assert descriptions == ["voltage = 220 (manual)", "voltage: 220 -> 225 (photo)"]


def test_fields_are_locked_after_submit(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    for step in ("step_1", "step_2", "step_3"):
        move(client, sid, step, "active")
        move(client, sid, step, "captured")
    client.post(f"/task-sessions/{sid}/submit")

    response = put_field(client, sid, "voltage", 230)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "session_closed"
