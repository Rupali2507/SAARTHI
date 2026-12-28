import io

import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFilter

from api.app.services import audio_service
from api.tests.conftest import make_current_reviewer


@pytest.fixture(autouse=True)
def temp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(audio_service, "UPLOAD_DIR", tmp_path)
    return tmp_path


def page_picture(blur=0, brightness=255, text=True) -> Image.Image:
    """A white page with lines of printed text."""
    image = Image.new("RGB", (900, 1200), (brightness,) * 3)
    if text:
        draw = ImageDraw.Draw(image)
        for row in range(30):
            draw.text(
                (60, 40 + row * 35),
                f"Line {row} of the service report 12345",
                fill="black",
            )
    return image.filter(ImageFilter.GaussianBlur(blur)) if blur else image


def png(image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def text_pdf(pages=1) -> bytes:
    pdf = pymupdf.open()
    for number in range(pages):
        pdf.new_page().insert_text((72, 100), f"Service report page {number + 1}")
    return pdf.tobytes()


def scanned_pdf(*images) -> bytes:
    pdf = pymupdf.open()
    for image in images:
        page = pdf.new_page()
        page.insert_image(page.rect, stream=png(image))
    return pdf.tobytes()


def upload(client, sid, data, mime, name="doc", **form):
    return client.post(
        f"/task-sessions/{sid}/evidence/upload",
        files={"file": (name, data, mime)},
        data={"step_id": "step_1"} | form,
    )


def test_a_text_pdf_is_accepted_with_page_pictures(client, new_session):
    pdf = text_pdf(pages=2)
    response = upload(client, new_session["id"], pdf, "application/pdf", "report.pdf")
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved["type"] == "document"
    assert saved["source_ref"] == "report.pdf"
    assert saved["quality"]["status"] == "accepted"
    assert saved["quality"]["page_count"] == 2
    assert (
        client.get(f"/evidence/{saved['id']}/file").content == pdf
    )  # the original, untouched
    for page in (1, 2):
        picture = client.get(f"/evidence/{saved['id']}/file?page={page}")
        assert picture.status_code == 200
        assert picture.headers["content-type"] == "image/jpeg"
    assert client.get(f"/evidence/{saved['id']}/file?page=3").status_code == 404


def test_each_page_is_checked_and_the_bad_one_is_named(client, new_session):
    pdf = scanned_pdf(page_picture(), page_picture(blur=6))
    saved = upload(client, new_session["id"], pdf, "application/pdf").json()
    quality = saved["quality"]
    assert quality["status"] == "rejected_quality"
    assert quality["bad_pages"] == [2]
    assert quality["pages"][0]["passed"] is True
    assert "too_blurry" in quality["pages"][1]["reasons"]
    assert "Page 2" in quality["message"]
    assert (
        client.get(f"/evidence/{saved['id']}/file").status_code == 200
    )  # kept, not hidden


def test_a_blank_page_is_flagged(client, new_session):
    pdf = scanned_pdf(page_picture(text=False))
    quality = upload(client, new_session["id"], pdf, "application/pdf").json()[
        "quality"
    ]
    assert quality["pages"][0]["reasons"] == ["blank_page"]


def test_a_photographed_page_as_document(client, new_session):
    response = upload(
        client, new_session["id"], png(page_picture()), "image/png", kind="document"
    )
    saved = response.json()
    assert saved["type"] == "document"
    assert saved["mime"] == "image/jpeg"
    assert saved["quality"]["kind"] == "image"
    assert saved["quality"]["status"] == "accepted"


def test_an_image_without_kind_is_still_a_photo(client, new_session):
    saved = upload(client, new_session["id"], png(page_picture()), "image/png").json()
    assert saved["type"] == "photo"


def test_the_same_document_twice_is_refused(client, new_session):
    pdf = text_pdf()
    first = upload(client, new_session["id"], pdf, "application/pdf").json()
    again = upload(client, new_session["id"], pdf, "application/pdf")
    assert again.status_code == 409
    assert again.json()["detail"]["details"]["evidence_id"] == first["id"]


@pytest.mark.parametrize(
    "data, mime, status, code",
    [
        (b"this is not a pdf", "application/pdf", 415, "unsupported_media_type"),
        (b"%PDF-1.4 broken", "application/pdf", 415, "unsupported_media_type"),
        (b"hello", "text/plain", None, None),
    ],
)
def test_bad_files_are_refused(client, new_session, data, mime, status, code):
    response = upload(client, new_session["id"], data, mime, kind="document")
    assert response.status_code == (status or 415)
    assert response.json()["detail"]["code"] == (code or "unsupported_media_type")


def test_too_many_pages_are_refused(client, new_session):
    response = upload(client, new_session["id"], text_pdf(pages=21), "application/pdf")
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "too_many_pages"


def test_a_password_pdf_is_refused(client, new_session):
    pdf = pymupdf.open()
    pdf.new_page()
    locked = pdf.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret", owner_pw="secret"
    )
    response = upload(client, new_session["id"], locked, "application/pdf")
    assert response.status_code == 415
    assert "password" in response.json()["detail"]["message"]


def test_a_rejected_document_is_in_the_audit_log(client, new_session):
    sid = new_session["id"]
    upload(client, sid, scanned_pdf(page_picture(blur=6)), "application/pdf")
    log = client.get(f"/task-sessions/{sid}/timeline").json()
    assert any(entry["event_type"] == "document_rejected" for entry in log)
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"]


def test_reviewers_cannot_upload_documents(client, new_session):
    make_current_reviewer(client)
    response = client.post(
        f"/task-sessions/{new_session['id']}/evidence/upload",
        files={"file": ("a.pdf", text_pdf(), "application/pdf")},
        headers={"X-Actor-Role": "reviewer"},
    )
    assert response.status_code == 403


def test_a_wrong_kind_is_refused(client, new_session):
    response = upload(
        client, new_session["id"], text_pdf(), "application/pdf", kind="video"
    )
    assert response.status_code == 422
