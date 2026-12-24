from api.tests.conftest import fill_fields


def say(client, sid, text):
    response = client.post(f"/task-sessions/{sid}/messages", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


def finish_mandatory(client, sid):
    for text in ["PUMP-17", "230", "Good"]:
        reply = say(client, sid, text)
    return reply


def step_state(reply, step_id):
    return next(s for s in reply["session"]["steps"] if s["step_id"] == step_id)


def test_chat_offers_the_optional_step_and_saves_the_note(client, new_session):
    sid = new_session["id"]
    reply = finish_mandatory(client, sid)
    assert "Optional: Add any extra notes" in reply["copilot_message"]["text"]
    reply = say(client, sid, "cover has some rust")
    assert step_state(reply, "step_4")["state"] == "captured"
    notes = client.get(f"/task-sessions/{sid}/evidence?step_id=step_4").json()
    assert notes[0]["content"] == "cover has some rust"


def test_the_optional_step_can_be_skipped_by_chat(client, new_session):
    sid = new_session["id"]
    finish_mandatory(client, sid)
    reply = say(client, sid, "skip")
    assert step_state(reply, "step_4")["state"] == "skipped_with_reason"
    assert reply["session"]["status"] == "ready_for_review"


def test_a_stuck_step_is_not_reported_as_done(client, new_session):
    sid = new_session["id"]
    for state in ["active", "escalated"]:
        client.post(f"/task-sessions/{sid}/steps/step_1/move", json={"state": state})
    reply = say(client, sid, "what is needed")
    assert "step_1" in reply["copilot_message"]["text"]


def test_audit_filters_and_actor_names(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    say(client, sid, "PUMP-17")
    url = f"/task-sessions/{sid}/timeline"

    step = client.get(f"{url}?step_id=step_1").json()
    assert step and all(e["step_id"] == "step_1" for e in step)

    worker = client.get(f"{url}?actor=worker").json()
    expected = f"worker:{new_session['worker_id']}"
    assert worker and {e["actor"] for e in worker} == {expected}

    both = client.get(f"{url}?actor=copilot&step_id=step_1").json()
    assert [e["event_type"] for e in both] == ["message_copilot"]
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]
