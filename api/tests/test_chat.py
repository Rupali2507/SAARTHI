def say(client, sid, text):
    response = client.post(f"/task-sessions/{sid}/messages", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


def test_the_whole_checklist_can_be_done_by_chat(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    reply = say(client, sid, "it shows 231 volts")
    assert reply["observations"][0]["value"] == "231"
    reply = say(client, sid, "Good, no damage")
    assert reply["session"]["status"] == "ready_for_review"
    assert len(client.get(f"/task-sessions/{sid}/messages").json()) == 6


def test_a_conclusion_is_refused_and_nothing_is_saved(client, new_session):
    sid = new_session["id"]
    reply = say(client, sid, "Is this safe to use?")
    assert reply["copilot_message"]["text"].startswith("I cannot give")
    assert reply["observations"] == []
    assert client.get(f"/task-sessions/{sid}/evidence").json() == []


def test_two_numbers_are_not_guessed(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    reply = say(client, sid, "230 or 240")
    assert reply["observations"] == []
    assert reply["session"]["current_step_id"] == "step_2"


def test_dont_know_is_recorded_as_not_observed(client, new_session):
    reply = say(client, new_session["id"], "I don't know")
    assert reply["observations"][0]["status"] == "not_observed"
    assert reply["session"]["current_step_id"] == "step_2"


def test_a_mandatory_step_cannot_be_skipped(client, new_session):
    reply = say(client, new_session["id"], "skip this")
    assert "mandatory" in reply["copilot_message"]["text"]


def test_a_correction_with_the_new_number(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    say(client, sid, "220")
    reply = say(client, sid, "that was wrong, 225")
    assert reply["observations"][0]["value"] == "225"
    assert reply["observations"][0]["version"] == 2
    assert reply["session"]["current_step_id"] == "step_3"


def test_a_correction_in_two_messages(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    reply = say(client, sid, "that was wrong")
    assert reply["observations"] == []
    reply = say(client, sid, "PUMP-71")
    assert reply["observations"][0]["field_id"] == "equipment_id"
    assert reply["observations"][0]["value"] == "PUMP-71"
    assert reply["session"]["current_step_id"] == "step_2"


def test_nothing_to_correct(client, new_session):
    reply = say(client, new_session["id"], "that was wrong")
    assert "nothing to correct" in reply["copilot_message"]["text"]


def test_a_spoken_number_is_saved_as_digits(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    reply = say(client, sid, "do sau tees volt")
    assert reply["observations"][0]["value"] == "230"


def test_the_wrong_unit_is_questioned(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17")
    reply = say(client, sid, "230 psi")
    assert reply["observations"] == []
    assert "measured in" in reply["copilot_message"]["text"]
