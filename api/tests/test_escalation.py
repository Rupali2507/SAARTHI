import pytest

from api.tests.conftest import make_current_reviewer


def ask(client, session_id, text):
    response = client.post(f"/task-sessions/{session_id}/messages", json={"text": text})
    return response.json()["copilot_message"]["text"]


def escalations(client, session_id):
    return client.get(f"/task-sessions/{session_id}/escalations").json()


@pytest.mark.parametrize(
    "question",
    ["Is this safe to use?", "kya ye safe hai", "क्या यह सुरक्षित है?"],
)
def test_a_safety_question_is_recorded_not_answered(client, new_session, question):
    ask(client, new_session["id"], question)

    items = escalations(client, new_session["id"])

    assert [(i["question"], i["status"]) for i in items] == [(question, "open")]


def test_the_reply_repeats_only_what_was_recorded(client, new_session):
    session_id = new_session["id"]
    client.put(
        f"/task-sessions/{session_id}/fields/voltage",
        json={"value": 180, "source_type": "manual"},
    )

    reply = ask(client, session_id, "Is this safe to use?")

    assert "recorded your question for a reviewer" in reply
    assert "Measured voltage: 180 V" in reply
    assert escalations(client, session_id)[0]["evidence_ids"]


def test_asking_twice_keeps_one_record(client, new_session):
    ask(client, new_session["id"], "Is this safe to use?")
    ask(client, new_session["id"], "Is this safe to use?")

    assert len(escalations(client, new_session["id"])) == 1


def ask_and_get_url(client, session_id):
    ask(client, session_id, "Is this safe to use?")
    item = escalations(client, session_id)[0]
    return f"/task-sessions/{session_id}/escalations/{item['id']}/reply"


def test_a_worker_cannot_answer_their_own_question(client, new_session):
    url = ask_and_get_url(client, new_session["id"])

    assert client.post(url, json={"response": "fine"}).status_code == 403
    assert client.get("/task-sessions/escalations/open").status_code == 403


def test_a_reviewer_reply_is_stored_and_logged(client, new_session):
    session_id = new_session["id"]
    url = ask_and_get_url(client, session_id)
    make_current_reviewer(client)
    assert len(client.get("/task-sessions/escalations/open").json()) == 1

    response = client.post(url, json={"response": "Do not use it. I will visit."})

    assert response.json()["status"] == "answered"
    assert client.get("/task-sessions/escalations/open").json() == []
    log = client.get(f"/task-sessions/{session_id}/timeline").json()
    assert any(row["event_type"] == "escalation_answered" for row in log)
    assert client.post(url, json={"response": "again"}).status_code == 409
