import io
import math
import wave
from array import array

import pytest

from api.app.services import audio_service, transcribe_service


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    return tmp_path


def silent_recording() -> bytes:
    """One second of silence."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\x00\x00" * 8000)
    return buffer.getvalue()


def upload(client, sid, data, mime="audio/wav"):
    return client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": ("clip", data, mime)},
        data={"step_id": "step_1"},
    )


def test_a_recording_becomes_evidence(client, new_session, temp_uploads):
    response = upload(client, new_session["id"], silent_recording())
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["type"] == "audio"
    assert len(saved["sha256"]) == 64

    [converted] = temp_uploads.glob("*.16k.wav")
    with wave.open(str(converted)) as audio:
        assert (audio.getframerate(), audio.getnchannels()) == (16000, 1)
    assert client.get(f"/evidence/{saved['id']}/file").content == silent_recording()


def test_the_same_recording_is_rejected_twice(client, new_session):
    first = upload(client, new_session["id"], silent_recording()).json()
    second = upload(client, new_session["id"], silent_recording())
    assert second.status_code == 409
    assert second.json()["detail"]["details"] == {"evidence_id": first["id"]}


@pytest.mark.parametrize("data, mime", [(b"hello", "text/plain"), (b"x", "audio/webm")])
def test_bad_files_are_rejected_and_not_kept(
    client, new_session, temp_uploads, data, mime
):
    assert upload(client, new_session["id"], data, mime).status_code == 415
    assert list(temp_uploads.iterdir()) == []


def test_large_files_are_rejected(client, new_session, monkeypatch):
    monkeypatch.setattr(audio_service, "MAX_BYTES", 100)
    assert upload(client, new_session["id"], silent_recording()).status_code == 413


def transcribe(client, sid, evidence_id):
    return client.post(
        f"/task-sessions/{sid}/transcribe", json={"evidence_id": evidence_id}
    )


def test_a_recording_is_transcribed_once(client, new_session, monkeypatch):
    calls = []

    def fake(path, prompt=None):
        calls.append(path)
        return {"text": "pressure paanch bar", "language": "hi", "words": []}

    monkeypatch.setattr(transcribe_service, "run_whisper", fake)
    sid = new_session["id"]
    evidence_id = upload(client, sid, recording()).json()["id"]

    first = transcribe(client, sid, evidence_id)
    assert first.status_code == 200, first.text
    assert first.json()["transcript"]["text"] == "pressure paanch bar"
    assert transcribe(client, sid, evidence_id).json() == first.json()
    assert len(calls) == 1
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


def test_a_broken_model_offers_typing(client, new_session, monkeypatch):
    def broken(path, prompt=None):
        raise MemoryError

    monkeypatch.setattr(transcribe_service, "run_whisper", broken)
    sid = new_session["id"]
    evidence_id = upload(client, sid, recording()).json()["id"]
    response = transcribe(client, sid, evidence_id)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "stt_unavailable"


def recording(loud: bool = True) -> bytes:
    """A tone between two short pauses, or only silence."""
    silence = [0] * 4000
    tone = [int(12000 * math.sin(i / 3)) if loud else 0 for i in range(8000)]
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(array("h", silence + tone + silence).tobytes())
    return buffer.getvalue()


def test_silence_is_never_sent_to_whisper(client, new_session, monkeypatch):
    def must_not_run(path, prompt=None):
        raise AssertionError("Whisper was called")

    monkeypatch.setattr(transcribe_service, "run_whisper", must_not_run)
    sid = new_session["id"]
    evidence_id = upload(client, sid, recording(loud=False)).json()["id"]
    transcript = transcribe(client, sid, evidence_id).json()["transcript"]
    assert transcript["text"] == ""
    assert transcript["quality"]["reasons"] == ["no_speech"]


def test_whisper_doubt_fails_the_gate(client, new_session, monkeypatch):
    def unsure(path, prompt=None):
        segment = {"avg_logprob": -1.4, "no_speech_prob": 0.8}
        return {"text": "Thank you.", "segments": [segment], "words": []}

    monkeypatch.setattr(transcribe_service, "run_whisper", unsure)
    sid = new_session["id"]
    evidence_id = upload(client, sid, recording()).json()["id"]
    quality = transcribe(client, sid, evidence_id).json()["transcript"]["quality"]
    assert quality["passed"] is False
    assert quality["reasons"] == ["probably_not_speech", "low_confidence"]


def test_a_real_ogg_labelled_as_webm_is_converted(client, new_session, temp_uploads):
    import shutil
    import subprocess

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed")
    ogg = temp_uploads.parent / "tone.ogg"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:a",
            "libvorbis",
            str(ogg),
        ],
        check=True,
    )
    response = upload(client, new_session["id"], ogg.read_bytes(), "audio/webm")
    assert response.status_code == 201


@pytest.mark.parametrize("mime", ["", "application/octet-stream", "video/webm"])
def test_a_recording_with_a_wrong_label_is_still_accepted(
    client, new_session, temp_uploads, mime
):
    response = upload(client, new_session["id"], silent_recording(), mime)
    assert response.status_code == 201
    assert response.json()["type"] == "audio"
