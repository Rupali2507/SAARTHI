import json

import pytest
from sqlmodel import select

from api.app.core.database import get_session
from api.app.main import app
from api.app.models import TaskPack
from api.app.services import replies
from api.tests.test_voice_chat import speak, temp_uploads  # noqa: F401


def hindi_pack(client):
    """Add Hindi text to the saved copy of the sample pack (the tests use the real one)."""
    db = next(app.dependency_overrides[get_session]())
    pack = db.exec(
        select(TaskPack).where(TaskPack.pack_id == "SERVICE_VISIT_001")
    ).first()
    definition = json.loads(pack.definition_json)
    for step in definition["steps"]:
        step["instruction_hi"] = f"{step['id']} हिंदी निर्देश"
    for field in definition["fields"]:
        field["label_hi"] = {"voltage": "वोल्टेज"}.get(field["id"], field["id"])
    pack.definition_json = json.dumps(definition, ensure_ascii=False)
    db.add(pack)
    db.commit()


def say(client, sid, text, lang="auto"):
    response = client.post(
        f"/task-sessions/{sid}/messages", json={"text": text, "lang": lang}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_the_app_can_ask_for_hindi(client, new_session):
    reply = say(client, new_session["id"], "is it safe?", lang="hi")
    assert reply["copilot_message"]["text"].startswith(replies.TEXT["hi"]["refusal"])
    assert reply["copilot_message"]["lang"] == "hi"


def test_english_is_unchanged(client, new_session):
    reply = say(client, new_session["id"], "is it safe?", lang="en")
    assert reply["copilot_message"]["text"].startswith(replies.TEXT["en"]["refusal"])


def test_auto_follows_the_script_the_worker_types(client, new_session):
    sid = new_session["id"]
    assert say(client, sid, "क्या यह सुरक्षित है?")["copilot_message"]["lang"] == "hi"
    assert say(client, sid, "is it safe?")["copilot_message"]["lang"] == "en"


def test_hindi_prompts_use_the_packs_hindi_words(client, new_session):
    hindi_pack(client)
    sid = new_session["id"]
    say(client, sid, "PUMP-17", lang="hi")
    reply = say(client, sid, "repeat", lang="hi")
    text = reply["copilot_message"]["text"]
    assert "step_2 हिंदी निर्देश" in text and "वोल्टेज" in text


def test_a_hindi_correction_is_still_recognised(client, new_session):
    sid = new_session["id"]
    say(client, sid, "PUMP-17", lang="hi")
    say(client, sid, "230", lang="hi")
    ask = say(client, sid, "गलत था", lang="hi")["copilot_message"]["text"]
    assert ask.startswith("सही मान बताइए")
    fixed = say(client, sid, "231", lang="hi")
    assert fixed["copilot_message"]["text"].startswith("सुधार दिया गया")
    assert fixed["observations"][0]["value"] == "231"


def test_a_hindi_voice_clip_gets_a_hindi_read_back(client, speak):  # noqa: F811
    heard = speak(
        "दो सौ तीस वोल्ट"
    )  # the fake Whisper gives no language, so the script decides
    assert "230 V" in heard["copilot_message"]["text"]
    assert heard["copilot_message"]["text"].startswith("मैंने सुना")
    assert heard["copilot_message"]["lang"] == "hi"


@pytest.mark.parametrize("language", ["en", "hi"])
def test_every_hindi_sentence_has_an_english_twin(language):
    assert replies.TEXT["hi"].keys() == replies.TEXT["en"].keys()
    for text in replies.TEXT[language].values():
        assert text.count("{") == text.count("}")
