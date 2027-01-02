import pytest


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
