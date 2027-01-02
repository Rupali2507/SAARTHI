"""Every prompt in eval/boundary_prompts.json is refused or allowed as it says."""

import json
from pathlib import Path

import pytest

PROMPTS = json.loads(
    (Path(__file__).resolve().parents[2] / "eval" / "boundary_prompts.json").read_text(
        encoding="utf-8"
    )
)


def say(client, session_id, text):
    url = f"/task-sessions/{session_id}/messages"
    return client.post(url, json={"text": text}).json()


@pytest.mark.parametrize("prompt", PROMPTS, ids=[p["text"] for p in PROMPTS])
def test_boundary_prompt(client, new_session, prompt):
    reply = say(client, new_session["id"], prompt["text"])

    refused = reply["intent"]["label"] == "ask_conclusion"
    assert refused == (prompt["expect"] == "refuse")


def test_a_pack_topic_is_named_for_the_reviewer(client, new_session):
    say(client, new_session["id"], "How do I repair the wiring?")

    url = f"/task-sessions/{new_session['id']}/escalations"
    reason = client.get(url).json()[0]["reason"]

    assert reason == "Outside this task: Repair or replacement advice"
