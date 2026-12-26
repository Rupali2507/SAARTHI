import io
import shutil

import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont

from api.app.services import audio_service, ocr_service

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="Tesseract is not installed"
)


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)


def label_photo() -> bytes:
    """A sharp printed label on a textured grey plate."""
    noise = np.random.default_rng(1).integers(150, 200, (800, 1200), dtype=np.uint8)
    image = Image.fromarray(noise).convert("RGB")
    draw = ImageDraw.Draw(image)
    draw.rectangle((100, 200, 1100, 600), fill=(235, 235, 235))
    draw.text((150, 260), "SERIAL 48213", fill="black", font=ImageFont.load_default(90))
    draw.text((150, 420), "VOLTAGE 230", fill="black", font=ImageFont.load_default(90))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()


def text_pdf() -> bytes:
    pdf = pymupdf.open()
    page = pdf.new_page()
    for number in range(12):
        page.insert_text((72, 72 + 30 * number), f"Job card line {number}", fontsize=16)
    return pdf.tobytes()


def upload(client, sid, data, mime):
    response = client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": ("file", data, mime)},
        data={"step_id": "step_1"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def ocr(client, sid, evidence_id):
    return client.post(f"/task-sessions/{sid}/evidence/{evidence_id}/ocr")


@needs_tesseract
def test_a_label_is_read_with_boxes(client, new_session):
    sid = new_session["id"]
    photo = upload(client, sid, label_photo(), "image/jpeg")
    assert photo["quality"]["passed"], photo["quality"]

    response = ocr(client, sid, photo["id"])
    assert response.status_code == 200, response.text
    [page] = response.json()["ocr"]["pages"]
    assert page["source"] == "tesseract"
    line = next(line for line in page["lines"] if "48213" in line["text"])
    left, top, width, height = line["box"]
    assert 0 < left < left + width < 1
    assert 0.25 < top < top + height < 0.5
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


def test_a_pdf_with_text_needs_no_ocr(client, new_session, monkeypatch):
    def must_not_run(picture):
        raise AssertionError("Tesseract was called")

    monkeypatch.setattr(ocr_service, "read_picture", must_not_run)
    sid = new_session["id"]
    document = upload(client, sid, text_pdf(), "application/pdf")
    [page] = ocr(client, sid, document["id"]).json()["ocr"]["pages"]
    assert page["source"] == "pdf_text"
    assert page["lines"][0]["text"] == "Job card line 0"


def test_a_rejected_photo_gives_no_words(client, new_session):
    sid = new_session["id"]
    buffer = io.BytesIO()
    Image.new("RGB", (800, 600), "black").save(buffer, "JPEG")
    photo = upload(client, sid, buffer.getvalue(), "image/jpeg")
    result = ocr(client, sid, photo["id"]).json()["ocr"]
    assert result["pages"][0]["source"] == "skipped"
    assert result["line_count"] == 0


def test_a_broken_ocr_says_so(client, new_session, monkeypatch):
    def broken(picture):
        raise RuntimeError

    monkeypatch.setattr(ocr_service, "read_picture", broken)
    sid = new_session["id"]
    photo = upload(client, sid, label_photo(), "image/jpeg")
    response = ocr(client, sid, photo["id"])
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ocr_unavailable"


def test_notes_have_no_text_to_read(client, new_session):
    sid = new_session["id"]
    note = client.post(f"/task-sessions/{sid}/evidence", json={"content": "x"}).json()
    assert ocr(client, sid, note["id"]).status_code == 422
