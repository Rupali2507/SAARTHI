import io
import json

import httpx
import numpy as np
import pytest
from PIL import Image

from api.app.services import audio_service, vision_service


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    monkeypatch.delenv("VISION_PROVIDER", raising=False)


@pytest.fixture
def photo(client, new_session):
    """photo() uploads a sharp picture, photo(black=True) one that fails."""
    sid = new_session["id"]

    def make(black=False):
        blocks = np.random.default_rng(1).integers(40, 220, (60, 80), dtype=np.uint8)
        pixels = np.kron(blocks, np.ones((10, 10), dtype=np.uint8))
        buffer = io.BytesIO()
        Image.fromarray(pixels * (not black)).convert("RGB").save(buffer, "JPEG")
        saved = client.post(
            f"/task-sessions/{sid}/evidence/upload",
            files={"file": ("p.jpg", buffer.getvalue(), "image/jpeg")},
            data={"step_id": "step_1"},
        ).json()
        return f"/task-sessions/{sid}/evidence/{saved['id']}"

    return make


BOX = {"left": 0.2, "top": 0.3, "width": 0.4, "height": 0.1}


def test_a_region_is_saved_and_listed(client, new_session, photo):
    url = photo()
    saved = client.post(url + "/regions", json=BOX | {"field_id": "voltage"})
    assert saved.status_code == 201, saved.text
    assert [r["field_id"] for r in client.get(url + "/regions").json()] == ["voltage"]
    sid = new_session["id"]
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


@pytest.mark.parametrize(
    "change, status",
    [
        ({"left": 0.8}, 422),
        ({"width": 0}, 422),
        ({"field_id": "colour"}, 404),
        ({"page": 2}, 422),
    ],
)
def test_bad_regions_are_refused(client, photo, change, status):
    url = photo()
    assert client.post(url + "/regions", json=BOX | change).status_code == status
    assert client.get(url + "/regions").json() == []


def test_a_failed_photo_takes_no_region(client, photo):
    response = client.post(photo(black=True) + "/regions", json=BOX)
    assert response.status_code == 409


def test_description_is_off_by_default(client, photo, monkeypatch):
    monkeypatch.setattr(vision_service.httpx, "post", None)  # must not be called
    response = client.post(photo() + "/describe")
    assert response.status_code == 503


def test_a_description_is_stored_without_judgments(client, photo, monkeypatch):
    answer = {
        "description": "A grey meter with a label. The wiring looks safe.",
        "visible_text": ["230 V"],
        "objects": ["meter"],
    }
    calls = []

    def post(url, **kwargs):
        calls.append(kwargs["json"])
        body = {"choices": [{"message": {"content": json.dumps(answer)}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setenv("VISION_PROVIDER", "groq")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(vision_service.httpx, "post", post)

    url = photo()
    first = client.post(url + "/describe")
    assert first.status_code == 200, first.text
    described = first.json()["description"]
    assert described["description"] == "A grey meter with a label."
    assert described["response"] == answer
    client.post(url + "/describe")
    assert len(calls) == 1
