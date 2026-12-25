import pytest

from api.app.services import audio_service, transcribe_service
from api.tests.test_audio_upload import recording, upload


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)


@pytest.fixture
def speak(client, new_session, monkeypatch):
    """speak("...") uploads a new clip that Whisper "hears" as those words."""
    sid = new_session["id"]
    client.post(f"/task-sessions/{sid}/messages", json={"text": "PUMP-17"})
    count = 0

    def say(text, loud=True):
        nonlocal count
        count += 1
        monkeypatch.setattr(
            transcribe_service, "run_whisper", lambda path, prompt=None: {"text": text}
        )
        # Extra bytes make every clip different, so none counts as a duplicate.
        clip = recording(loud) + bytes(count * 2)
        evidence_id = upload(client, sid, clip).json()["id"]
        response = client.post(
            f"/task-sessions/{sid}/messages/voice", json={"evidence_id": evidence_id}
        )
        assert response.status_code == 201, response.text
        return response.json() | {"evidence_id": evidence_id, "sid": sid}

    return say


def typed(client, sid, text):
    return client.post(f"/task-sessions/{sid}/messages", json={"text": text}).json()


def test_a_value_is_saved_only_after_yes(client, speak):
    heard = speak("Hello it's Rupali, two hundred thirty volts")
    assert "230 V. Is that right?" in heard["copilot_message"]["text"]
    assert heard["observations"] == []

    reply = typed(client, heard["sid"], "yes")
    [saved] = reply["observations"]
    assert (saved["value"], saved["status"], saved["source_type"]) == (
        "230",
        "confirmed",
        "voice",
    )
    assert heard["evidence_id"] in saved["evidence_ids"]
    assert reply["session"]["current_step_id"] == "step_3"


def test_no_saves_nothing(client, speak):
    heard = speak("230 volts")
    reply = typed(client, heard["sid"], "nahi")
    assert reply["observations"] == []
    assert reply["session"]["current_step_id"] == "step_2"
    assert typed(client, heard["sid"], "yes")["observations"] == []


def test_yes_can_be_spoken(speak):
    speak("230 volts")
    assert speak("Haan.")["observations"][0]["value"] == "230"


def test_an_unclear_yes_keeps_the_question_open(speak):
    speak("230 volts")
    assert speak("yes", loud=False)["observations"] == []
    assert speak("yes")["observations"][0]["value"] == "230"


@pytest.mark.parametrize("words", ["pressure 5 bar", "230 or 240", "is it safe?"])
def test_nothing_is_proposed_for_doubtful_words(client, speak, words):
    heard = speak(words)
    assert "Is that right" not in heard["copilot_message"]["text"]
    assert typed(client, heard["sid"], "yes")["observations"] == []
