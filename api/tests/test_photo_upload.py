import io

import numpy as np
import pytest
from PIL import Image, ImageFilter

from api.app.services import audio_service


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    return tmp_path


def picture(seed=1, blur=0, brightness=1.0, exif=False) -> bytes:
    """Random grey blocks: sharp edges, like print on a label."""
    blocks = np.random.default_rng(seed).integers(40, 220, (60, 80), dtype=np.uint8)
    pixels = np.kron(blocks, np.ones((10, 10))) * brightness
    image = Image.fromarray(pixels.astype(np.uint8)).convert("RGB")
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur))
    options = {}
    if exif:
        tags = Image.Exif()
        tags[0x010F] = "SecretPhoneMaker"
        options["exif"] = tags
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", **options)
    return buffer.getvalue()


def upload(client, sid, data, mime="image/jpeg", step_id="step_1"):
    return client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": ("photo.jpg", data, mime)},
        data={"step_id": step_id},
    )


def test_a_sharp_photo_is_accepted(client, new_session):
    response = upload(client, new_session["id"], picture())
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["type"] == "photo"
    assert saved["quality"]["status"] == "accepted"
    url = f"/evidence/{saved['id']}/file"
    assert client.get(url).status_code == 200
    assert client.get(url + "?display=true").status_code == 200


@pytest.mark.parametrize(
    "options, reason",
    [({"blur": 8}, "too_blurry"), ({"brightness": 0.2}, "too_dark")],
)
def test_a_bad_photo_is_kept_and_explained(client, new_session, options, reason):
    quality = upload(client, new_session["id"], picture(**options)).json()["quality"]
    assert quality["status"] == "rejected_quality"
    assert reason in quality["reasons"]
    assert "retake" in quality["message"]


def test_three_failures_open_the_way_out(client, new_session):
    sid = new_session["id"]
    answers = [
        upload(client, sid, picture(seed, blur=8)).json()["quality"]
        for seed in (1, 2, 3)
    ]
    assert [a["can_report_unavailable"] for a in answers] == [False, False, True]


def test_metadata_is_removed(client, new_session):
    original = picture(exif=True)
    assert b"SecretPhoneMaker" in original
    saved = upload(client, new_session["id"], original).json()
    assert (
        b"SecretPhoneMaker" not in client.get(f"/evidence/{saved['id']}/file").content
    )


def test_the_same_photo_is_rejected(client, new_session):
    upload(client, new_session["id"], picture())
    second = upload(client, new_session["id"], picture())
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "duplicate_file"


def test_a_file_that_is_not_a_photo_is_refused(client, new_session, temp_uploads):
    assert upload(client, new_session["id"], b"hello").status_code == 415
    assert list(temp_uploads.iterdir()) == []
