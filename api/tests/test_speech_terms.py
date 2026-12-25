from api.app.services import speech_terms, transcribe_service
from api.tests.test_audio_upload import (  # noqa: F401  (temp_uploads is an autouse fixture)
    recording,
    temp_uploads,
    transcribe,
    upload,
)

PACK = {
    "terminology": [
        {
            "term": "voltage",
            "translations": {"en": "Voltage", "hi": "वोल्टेज"},
            "unit": "V",
        },
        {
            "term": "pressure",
            "translations": {"en": "Pressure", "hi": "दबाव"},
            "unit": "bar",
        },
    ],
    "fields": [
        {"id": "voltage", "label": "Voltage", "unit": "V", "label_hi": "वोल्टेज"},
        {"id": "equipment_id", "label": "Equipment ID"},
    ],
}


def test_the_prompt_lists_the_packs_own_words_once():
    prompt = speech_terms.terms_prompt(PACK)
    assert prompt.startswith("Equipment words:")
    assert "वोल्टेज" in prompt and "volts" in prompt and "Equipment ID" in prompt
    assert prompt.lower().count("voltage") == 1  # Voltage appears twice in the pack


def test_a_pack_without_words_gives_no_prompt():
    assert speech_terms.terms_prompt({"steps": []}) is None


def test_the_prompt_stays_short():
    big = {
        "terminology": [
            {"term": str(i), "translations": {"en": f"word number {i}"}}
            for i in range(200)
        ]
    }
    assert len(speech_terms.terms_prompt(big)) <= speech_terms.MAX_CHARS + 1


def _capture_prompt(monkeypatch):
    seen = []

    def fake(path, prompt=None):
        seen.append(prompt)
        return {"text": "ok", "language": "en", "quality": {"passed": True}}

    monkeypatch.setattr(transcribe_service, "_checked_transcript", fake)
    return seen


def test_the_task_words_reach_whisper(client, new_session, monkeypatch):
    seen = _capture_prompt(monkeypatch)
    sid = new_session["id"]
    transcribe(client, sid, upload(client, sid, recording()).json()["id"])
    assert "वोल्टेज" in seen[0]


def test_the_terms_can_be_switched_off(client, new_session, monkeypatch):
    monkeypatch.setenv("STT_TERMS", "off")
    seen = _capture_prompt(monkeypatch)
    sid = new_session["id"]
    transcribe(client, sid, upload(client, sid, recording()).json()["id"])
    assert seen == [None]


def test_groq_gets_the_prompt(monkeypatch, tmp_path):
    import httpx

    sent = {}

    def reply(url, **kwargs):
        sent.update(kwargs["data"])
        body = {"text": "x", "language": "english", "words": [], "segments": []}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setenv("STT_PROVIDER", "groq")
    monkeypatch.setenv("STT_API_KEY", "k")
    monkeypatch.setattr(transcribe_service.httpx, "post", reply)
    path = tmp_path / "c.wav"
    path.write_bytes(b"a")
    transcribe_service.run_whisper(path, "Equipment words: Voltage.")
    assert sent["prompt"] == "Equipment words: Voltage."
