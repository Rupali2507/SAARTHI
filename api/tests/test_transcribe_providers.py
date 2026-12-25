import httpx

from api.app.services import transcribe_service as stt

BODY = {
    "text": " pressure paanch bar ",
    "language": "Hindi",
    "words": [{"word": "pressure", "start": 0.1, "end": 0.6}],
    "segments": [{"avg_logprob": -0.21, "no_speech_prob": 0.01}],
}


def use_groq(monkeypatch, tmp_path, reply):
    monkeypatch.setenv("STT_PROVIDER", "groq")
    monkeypatch.setenv("STT_API_KEY", "test-key")
    monkeypatch.setattr(stt.httpx, "post", reply)
    path = tmp_path / "clip.wav"
    path.write_bytes(b"audio")
    return path


def test_groq_replies_are_stored_in_our_shape(monkeypatch, tmp_path):
    def reply(url, **kwargs):
        return httpx.Response(200, json=BODY, request=httpx.Request("POST", url))

    result = stt.run_whisper(use_groq(monkeypatch, tmp_path, reply))
    assert result["text"] == "pressure paanch bar"
    assert (result["provider"], result["language"]) == ("groq", "hi")
    assert result["words"][0]["confidence"] is None
    assert result["segments"][0]["avg_logprob"] == -0.21


def test_the_laptop_takes_over_when_groq_fails(monkeypatch, tmp_path):
    def reply(url, **kwargs):
        raise httpx.ConnectError("offline")

    path = use_groq(monkeypatch, tmp_path, reply)
    monkeypatch.setattr(
        stt, "run_local", lambda p, prompt=None: {"text": "x", "provider": "local"}
    )
    assert stt.run_whisper(path)["fallback_from"] == "groq"
