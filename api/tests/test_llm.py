import json

import httpx
import pytest

from api.app.services import llm


def say(client, sid, text):
    response = client.post(f"/task-sessions/{sid}/messages", json={"text": text})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def model(monkeypatch):
    """A fake model. Set `label` or `wording` to choose what it answers."""
    answers = {"label": "provide_observation", "wording": "Look at the machine."}

    def fake_post(payload):
        is_intent = "response_format" in payload
        content = (
            json.dumps({"label": answers["label"]})
            if is_intent
            else answers["wording"]
        )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": content}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 10},
            },
            request=httpx.Request("POST", "http://test"),
        )

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(llm, "_post", fake_post)
    return answers


def llm_calls(client, sid):
    calls = client.get(f"/task-sessions/{sid}/metrics").json()["calls"]
    return [c for c in calls if c["kind"] == "llm"]


def test_tokens_and_cost_are_logged(client, new_session, model):
    sid = new_session["id"]
    say(client, sid, "it says PUMP seventeen")
    [row] = llm_calls(client, sid)
    assert row["count"] == 2  # one intent call, one rephrase
    assert row["tokens_in"] == 200
    assert row["tokens_out"] == 20
    assert row["cost_usd"] > 0


def test_the_model_can_stop_a_value_being_saved(client, new_session, model):
    model["label"] = "ask_conclusion"
    reply = say(client, new_session["id"], "good to run this thing")
    assert reply["intent"]["method"] == "llm"
    assert reply["copilot_message"]["text"].startswith("I cannot give")
    assert reply["observations"] == []


@pytest.mark.parametrize("label", ["skip", "correction", "dont_know"])
def test_the_model_cannot_change_the_record(client, new_session, model, label):
    sid = new_session["id"]
    model["label"] = label
    reply = say(client, sid, "no idea about this")
    assert "not changed anything" in reply["copilot_message"]["text"]
    assert client.get(f"/task-sessions/{sid}/evidence").json() == []


def test_a_question_is_never_turned_into_a_value(client, new_session, model):
    reply = say(client, new_session["id"], "maybe PUMP 17?")
    assert reply["intent"]["label"] == "other"
    assert reply["observations"] == []


def test_the_rephrased_text_is_used(client, new_session, model):
    reply = say(client, new_session["id"], "repeat")
    assert reply["copilot_message"]["text"].startswith("Look at the machine. Please")


@pytest.mark.parametrize("wording", ["It is safe to touch.", "Check 5 bolts."])
def test_a_doubtful_rephrasing_is_dropped(client, new_session, model, wording):
    model["wording"] = wording
    reply = say(client, new_session["id"], "repeat")
    assert reply["copilot_message"]["text"].startswith("Inspect the equipment")


def test_chat_still_works_when_the_model_is_down(client, new_session, monkeypatch):
    def broken(payload):
        raise httpx.ConnectError("offline")

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(llm, "_post", broken)
    reply = say(client, new_session["id"], "it says PUMP-17")
    assert reply["intent"]["method"] == "rule"
    assert reply["observations"][0]["field_id"] == "equipment_id"