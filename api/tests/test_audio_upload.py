import io
import wave

import pytest

from api.app.services import audio_service


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    return tmp_path


def recording() -> bytes:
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
    response = upload(client, new_session["id"], recording())
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["type"] == "audio"
    assert len(saved["sha256"]) == 64

    [converted] = temp_uploads.glob("*.16k.wav")
    with wave.open(str(converted)) as audio:
        assert (audio.getframerate(), audio.getnchannels()) == (16000, 1)
    assert client.get(f"/evidence/{saved['id']}/file").content == recording()


def test_the_same_recording_is_rejected_twice(client, new_session):
    first = upload(client, new_session["id"], recording()).json()
    second = upload(client, new_session["id"], recording())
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
    assert upload(client, new_session["id"], recording()).status_code == 413