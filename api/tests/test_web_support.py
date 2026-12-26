"""What the web screens rely on: a next command and Hindi labels."""


def test_next_is_understood_and_saves_nothing(client, new_session):
    sid = new_session["id"]
    url = f"/task-sessions/{sid}/messages"
    reply = client.post(url, json={"text": "next"}).json()
    assert reply["intent"]["label"] == "go_next"
    assert reply["observations"] == []
    assert reply["copilot_message"]["pending"] is None


def test_hindi_text_is_sent_to_the_screen(client, new_session):
    sid = new_session["id"]
    assert client.get(f"/task-sessions/{sid}/fields").json()[0]["label_hi"]
    assert new_session["steps"][0]["instruction_hi"]
