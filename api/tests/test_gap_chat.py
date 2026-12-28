from api.tests.conftest import make_current_reviewer


def chat(client, sid):
    return client.get(f"/task-sessions/{sid}/messages").json()


def ask(client, sid, lang="en"):
    return client.post(f"/task-sessions/{sid}/gaps/ask?lang={lang}")


def test_gap_questions_appear_in_the_chat(client, new_session):
    sid = new_session["id"]
    client.post(f"/task-sessions/{sid}/evidence", json={"content": "voltage 230 V"})
    client.post(f"/task-sessions/{sid}/extract")

    response = ask(client, sid)
    assert response.status_code == 201
    message = response.json()
    assert message["sender"] == "copilot"
    lines = message["text"].split("\n")
    assert lines[0] == "Here is what is left: 1 to check, 2 still missing."
    assert "check it" in lines[1]  # the value found comes before what is missing
    assert "I still need" in lines[2]
    assert chat(client, sid)[-1]["id"] == message["id"]


def test_asking_twice_adds_nothing(client, new_session):
    sid = new_session["id"]
    first = ask(client, sid).json()
    again = ask(client, sid)
    assert again.json()["id"] == first["id"]
    assert len(chat(client, sid)) == 1


def test_it_asks_again_when_something_changed(client, new_session):
    sid = new_session["id"]
    first = ask(client, sid).json()
    client.put(
        f"/task-sessions/{sid}/fields/voltage",
        json={"value": "230", "source_type": "manual"},
    )
    assert ask(client, sid).json()["id"] != first["id"]


def test_a_long_list_is_cut_with_a_count(client, new_session, monkeypatch):
    from api.app.services import chat_service

    monkeypatch.setattr(chat_service, "GAPS_SHOWN", 1)
    sid = new_session["id"]
    lines = ask(client, sid).json()["text"].split("\n")
    assert lines[0].startswith("Here is what is left: 0 to check, 3 still missing")
    assert lines[-1] == "And 2 more."


def test_hindi(client, new_session):
    text = ask(client, new_session["id"], lang="hi").json()["text"]
    assert "बाकी" in text and "चाहिए" in text


def test_nothing_missing(client, new_session):
    sid = new_session["id"]
    for field, value in [
        ("equipment_id", "P-7"),
        ("voltage", "230"),
        ("condition", "good"),
    ]:
        client.put(
            f"/task-sessions/{sid}/fields/{field}",
            json={"value": value, "source_type": "manual"},
        )
    assert ask(client, sid).json()["text"].startswith("Every required value")


def test_audit_chain_stays_valid_and_reviewers_cannot_ask(client, new_session):
    sid = new_session["id"]
    ask(client, sid)
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]
    make_current_reviewer(client)
    blocked = client.post(
        f"/task-sessions/{sid}/gaps/ask", headers={"X-Actor-Role": "reviewer"}
    )
    assert blocked.status_code == 403


def test_an_unknown_session_is_404(client):
    assert ask(client, 9999).status_code == 404
