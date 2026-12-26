"""Store a document (PDF, JPG or PNG) as evidence: the original kept, every page checked."""

import hashlib
import json
import re
import uuid
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image
from sqlmodel import Session, select

from api.app.models import Evidence
from api.app.schemas.evidence import EvidenceRead
from api.app.services import (
    audio_service,
    evidence_service,
    photo_quality,
    photo_service,
)
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

MIMES = {"application/pdf", "image/jpeg", "image/png"}
MAX_BYTES = 15 * 1024 * 1024
MAX_PAGES = 20
PAGE_SIDE = 2000  # longest side of a rendered page, in pixels
PAGE_DPI = 150


def page_path(original: Path, page: int) -> Path:
    return original.with_name(f"{original.stem}.page{page}.jpg")


def _documents(session_id: int, db: Session) -> list[Evidence]:
    query = select(Evidence).where(
        Evidence.task_session_id == session_id, Evidence.type == "document"
    )
    return list(db.exec(query).all())


def _read_pdf(data: bytes) -> list[tuple[Image.Image, int]]:
    """Render each page to a picture. Returns (picture, characters in the text layer)."""
    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        raise MoveError(
            415, "unsupported_media_type", "This PDF could not be read"
        ) from None
    with pdf:
        if pdf.needs_pass:
            raise MoveError(415, "unsupported_media_type", "This PDF needs a password")
        if pdf.page_count == 0:
            raise MoveError(415, "unsupported_media_type", "This PDF has no pages")
        if pdf.page_count > MAX_PAGES:
            raise MoveError(
                413,
                "too_many_pages",
                f"The limit is {MAX_PAGES} pages",
                {"pages": pdf.page_count},
            )
        pages = []
        for page in pdf:
            zoom = min(
                PAGE_DPI / 72, PAGE_SIDE / max(page.rect.width, page.rect.height)
            )
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            picture = Image.frombytes(
                "RGB", (pixmap.width, pixmap.height), pixmap.samples
            )
            pages.append((picture, len(page.get_text().strip())))
        return pages


def save_document(
    session_id: int,
    step_id: str | None,
    content_type: str | None,
    data: bytes,
    filename: str | None,
    db: Session,
    supplied: str | None = None,  # pack asset id; only the server sets this
) -> EvidenceRead:
    task_session = evidence_service._open_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    if step_id and step_id not in {s["id"] for s in definition["steps"]}:
        raise ValueError(f"Step '{step_id}' is not part of this session")
    content_type = (content_type or "").lower()
    if content_type not in MIMES:
        raise MoveError(
            415, "unsupported_media_type", "Send a PDF, JPG or PNG document"
        )
    if len(data) > MAX_BYTES:
        raise MoveError(413, "file_too_large", "The limit is 15 MB")

    if content_type == "application/pdf":
        if not data.startswith(b"%PDF"):
            raise MoveError(415, "unsupported_media_type", "This PDF could not be read")
        kept, mime, extension = (
            data,
            "application/pdf",
            "pdf",
        )  # the original, untouched
        rendered = _read_pdf(data)
    else:
        picture, kept = photo_service._clean(data)  # upright, location data removed
        mime, extension = "image/jpeg", "jpg"
        rendered = [(picture, 0)]

    digest = hashlib.sha256(kept).hexdigest()
    for earlier in _documents(session_id, db):
        if earlier.sha256 == digest:
            raise MoveError(
                409,
                "duplicate_file",
                "This document was already uploaded",
                {"evidence_id": earlier.id},
            )

    pages = []
    for number, (picture, characters) in enumerate(rendered, start=1):
        pixels = np.array(picture)[:, :, ::-1].copy()
        measured = photo_quality.measure_document_page(pixels, has_text=characters > 0)
        reasons = measured.pop("reasons")
        pages.append(
            measured
            | {
                "page": number,
                "text_characters": characters,
                "passed": not reasons,
                "reasons": reasons,
                "message": " ".join(
                    photo_quality.DOCUMENT_MESSAGES[r] for r in reasons
                ),
            }
        )
    bad_pages = [p["page"] for p in pages if not p["passed"]]
    quality = {
        "kind": "pdf" if extension == "pdf" else "image",
        "page_count": len(pages),
        "pages": pages,
        "bad_pages": bad_pages,
        "passed": not bad_pages,
        "status": "rejected_quality" if bad_pages else "accepted",
        "message": " ".join(
            f"Page {p['page']}: {p['message']}" for p in pages if not p["passed"]
        ),
    }

    audio_service.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = audio_service.UPLOAD_DIR / f"{uuid.uuid4().hex}.{extension}"
    path.write_bytes(kept)
    for number, (picture, _) in enumerate(rendered, start=1):
        small = picture.copy()
        small.thumbnail((photo_service.DISPLAY_SIDE, photo_service.DISPLAY_SIDE))
        small.save(page_path(path, number), "JPEG", quality=85)

    name = re.sub(r"[^\w. -]", "_", Path(filename or "").name)[:120] or None
    evidence = evidence_service._add_evidence(
        db,
        task_session,
        step_id=step_id,
        type="document",
        capture_method="pack" if supplied else "file",
        source_ref=f"pack:{supplied}" if supplied else name,
        actor="system" if supplied else None,
        file_path=str(path),
        mime=mime,
        size_bytes=len(kept),
        sha256=digest,
        quality=json.dumps(quality),
    )
    if bad_pages:
        add_audit_log(
            db,
            session_id,
            "document_rejected",
            f"evidence {evidence.id}: pages {', '.join(map(str, bad_pages))}",
            actor="system",
            step_id=step_id,
        )
    db.commit()
    db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())
