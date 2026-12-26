"""Printed text in photos and documents, with where it is and how sure we are.

A PDF page that already holds text is read directly, which is exact. Everything else
goes to Tesseract. Boxes are [left, top, width, height] as shares of the page (0 to 1),
so they fit any copy of the picture.
"""

import json
import os
import time
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image
from sqlmodel import Session

from api.app.models import Evidence
from api.app.schemas.evidence import EvidenceRead
from api.app.services import document_service, evidence_service
from api.app.services.metrics_service import record_call
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

LOW_CONFIDENCE = 0.6  # a line below this counts as unreadable
OCR_DPI = 200
MIN_SIDE = 1500  # smaller pictures are enlarged first; Tesseract likes big letters


def _box(left, top, right, bottom, width, height) -> list[float]:
    values = (
        left / width,
        top / height,
        (right - left) / width,
        (bottom - top) / height,
    )
    return [round(value, 4) for value in values]


def read_picture(picture: Image.Image) -> list[dict]:
    """Tesseract's words, joined into lines."""
    grey = picture.convert("L")
    scale = max(1.0, MIN_SIDE / max(grey.size))
    if scale > 1:
        grey = grey.resize((round(grey.width * scale), round(grey.height * scale)))
    data = pytesseract.image_to_data(
        grey,
        lang=os.getenv("OCR_LANG", "eng"),
        output_type=pytesseract.Output.DICT,
        timeout=60,
    )

    lines: dict[tuple, list] = {}
    for i, word in enumerate(data["text"]):
        confidence = float(data["conf"][i])
        if not word.strip() or confidence < 0:
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        left, top = data["left"][i], data["top"][i]
        right, bottom = left + data["width"][i], top + data["height"][i]
        lines.setdefault(key, []).append(
            (word, confidence / 100, left, top, right, bottom)
        )

    result = []
    for words in lines.values():
        confidence = round(sum(w[1] for w in words) / len(words), 3)
        result.append(
            {
                "text": " ".join(w[0] for w in words),
                "confidence": confidence,
                "readable": confidence >= LOW_CONFIDENCE,
                "box": _box(
                    min(w[2] for w in words),
                    min(w[3] for w in words),
                    max(w[4] for w in words),
                    max(w[5] for w in words),
                    *grey.size,
                ),
            }
        )
    return result


def _pdf_text(page) -> list[dict]:
    """Lines from the PDF's own text layer. Nothing is guessed."""
    result = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                rect = pymupdf.Rect(line["bbox"]) * page.rotation_matrix
                result.append(
                    {
                        "text": text,
                        "confidence": 1.0,
                        "readable": True,
                        "box": _box(*rect, page.rect.width, page.rect.height),
                    }
                )
    return result


def extract(evidence: Evidence) -> dict:
    """Read every page that passed the quality check. A bad page gives no words."""
    path = Path(evidence.file_path)
    quality = json.loads(evidence.quality or "{}")
    bad_pages = set(quality.get("bad_pages", []))
    if evidence.type == "photo" and not quality.get("passed"):
        bad_pages = {1}

    pages = []
    if evidence.mime == "application/pdf":
        with pymupdf.open(path) as pdf:
            for number, page in enumerate(pdf, start=1):
                if number in bad_pages:
                    pages.append({"page": number, "source": "skipped", "lines": []})
                elif lines := _pdf_text(page):
                    pages.append({"page": number, "source": "pdf_text", "lines": lines})
                else:
                    zoom = min(
                        OCR_DPI / 72,
                        document_service.PAGE_SIDE
                        / max(page.rect.width, page.rect.height),
                    )
                    pixmap = page.get_pixmap(
                        matrix=pymupdf.Matrix(zoom, zoom), alpha=False
                    )
                    size = (pixmap.width, pixmap.height)
                    picture = Image.frombytes("RGB", size, pixmap.samples)
                    lines = read_picture(picture)
                    pages.append(
                        {"page": number, "source": "tesseract", "lines": lines}
                    )
    elif bad_pages:
        pages.append({"page": 1, "source": "skipped", "lines": []})
    else:
        with Image.open(path) as picture:
            lines = read_picture(picture)
        pages.append({"page": 1, "source": "tesseract", "lines": lines})

    lines = [line for page in pages for line in page["lines"]]
    return {
        "pages": pages,
        "line_count": len(lines),
        "unreadable_lines": sum(not line["readable"] for line in lines),
    }


def run_ocr(session_id: int, evidence_id: int, db: Session) -> EvidenceRead:
    evidence_service._open_session(session_id, db)
    evidence = db.get(Evidence, evidence_id)
    if not evidence or evidence.task_session_id != session_id:
        raise ValueError("Evidence not found")
    if evidence.type not in ("photo", "document"):
        raise MoveError(422, "invalid_value", "Only photos and documents have text")
    evidence_service.check_not_replaced(evidence)

    if evidence.ocr is None:  # written once, never replaced
        started = time.perf_counter()
        try:
            result = extract(evidence)
        except Exception as error:  # noqa: BLE001
            raise MoveError(
                503,
                "ocr_unavailable",
                "Could not read the text. Mark the value or type it.",
                {"error": type(error).__name__},
            )
        evidence.ocr = json.dumps(result, ensure_ascii=False)
        db.add(evidence)
        add_audit_log(
            db,
            session_id,
            "evidence_ocr",
            f"evidence {evidence.id}: {result['line_count']} lines, "
            f"{result['unreadable_lines']} unreadable",
            actor="system",
            step_id=evidence.step_id,
        )
        db.commit()
        record_call(
            db,
            kind="ocr",
            name="tesseract",
            duration_ms=(time.perf_counter() - started) * 1000,
            task_session_id=session_id,
            input_size=evidence.size_bytes,
        )
        db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())
