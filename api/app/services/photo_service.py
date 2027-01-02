"""Store a photo as evidence: metadata removed, quality checked, never hidden."""

import hashlib
import io
import json
import uuid
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import Session, select

from api.app.models import Evidence, TaskSession
from api.app.schemas.evidence import EvidenceRead
from api.app.services import (
    audio_service,
    evidence_service,
    photo_quality,
    photo_requirements,
)
from api.app.services.rule_runner import rerun
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

MIMES = {"image/jpeg", "image/png"}
CAPTURE_METHODS = {"camera", "gallery"}
MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 50_000_000  # stops a tiny file that unpacks into a huge picture
DISPLAY_SIDE = 1280
FAILURES_BEFORE_GIVING_UP = 3


def display_path(original: Path) -> Path:
    return original.with_name(original.stem + ".display.jpg")


def _clean(data: bytes) -> tuple[Image.Image, bytes]:
    """Turn the photo upright and save it again without metadata (GPS, device)."""
    try:
        picture = Image.open(io.BytesIO(data))
        if picture.width * picture.height > MAX_PIXELS:
            raise MoveError(413, "file_too_large", "The picture has too many pixels")
        picture = ImageOps.exif_transpose(picture).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise MoveError(415, "unsupported_media_type", "This photo could not be read")
    picture.info.clear()
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=95)
    return picture, buffer.getvalue()


def _photos(session_id: int, db: Session) -> list[Evidence]:
    query = (
        select(Evidence)
        .where(Evidence.task_session_id == session_id, Evidence.type == "photo")
        .order_by(Evidence.id)
    )
    return list(db.exec(query).all())


def _worker_photos(photos: list[Evidence]) -> list[Evidence]:
    """The worker's own photos that are still current: no pack assets, no replaced."""
    replaced = {photo.supersedes_id for photo in photos}
    return [
        photo
        for photo in photos
        if photo.capture_method != "pack" and photo.id not in replaced
    ]


def save_photo(
    session_id: int,
    step_id: str | None,
    content_type: str | None,
    data: bytes,
    capture_method: str,
    subject: str | None,
    db: Session,
    supplied: str | None = None,  # pack asset id; only the server sets this
) -> EvidenceRead:
    task_session = evidence_service._open_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    if step_id and step_id not in {s["id"] for s in definition["steps"]}:
        raise ValueError(f"Step '{step_id}' is not part of this session")
    if subject:
        step = next((s for s in definition["steps"] if s["id"] == step_id), None)
        subjects = [r["subject"] for r in (step or {}).get("photo_requirements", [])]
        if subject not in subjects:
            raise MoveError(
                422,
                "invalid_value",
                "This step does not ask for that kind of photo",
                {"subjects": subjects},
            )
    if (content_type or "").lower() not in MIMES:
        raise MoveError(415, "unsupported_media_type", "Send a JPG or PNG photo")
    if supplied:
        capture_method = "pack"
    elif capture_method not in CAPTURE_METHODS:
        raise MoveError(422, "invalid_value", "capture_method: camera or gallery")
    if len(data) > MAX_BYTES:
        raise MoveError(413, "file_too_large", "The limit is 15 MB")

    picture, cleaned = _clean(data)
    digest = hashlib.sha256(cleaned).hexdigest()
    earlier = _photos(session_id, db)
    for photo in earlier:
        if photo.sha256 == digest:
            raise MoveError(
                409,
                "duplicate_file",
                "This photo was already uploaded",
                {"evidence_id": photo.id},
            )

    pixels = np.array(picture)[:, :, ::-1].copy()  # RGB to OpenCV's BGR
    quality = photo_quality.measure_photo(pixels)
    reasons = quality.pop("reasons")
    quality["hash"] = photo_quality.picture_hash(pixels)

    # A look-alike is only a warning: two honest photos of one meter look alike.
    mine = [] if supplied else _worker_photos(earlier)
    distances = {
        photo.id: photo_quality.distance(
            quality["hash"], json.loads(photo.quality)["hash"]
        )
        for photo in mine
    }
    limit = photo_quality.MAX_HASH_DISTANCE
    quality["looks_like"] = [i for i, apart in distances.items() if apart <= limit]
    if distances:
        nearest = min(distances.values())
        quality["checks"].append(  # a warning only, so it is not in the reasons
            photo_quality.check("near_duplicate", nearest, limit, nearest <= limit)
        )

    failed_in_a_row = 0
    if reasons and not supplied:
        failed_in_a_row = 1
        for photo in reversed([p for p in mine if p.step_id == step_id]):
            if json.loads(photo.quality)["passed"]:
                break
            failed_in_a_row += 1
    quality |= {
        "passed": not reasons,
        "status": "rejected_quality" if reasons else "accepted",
        "reasons": reasons,
        "message": " ".join(photo_quality.MESSAGES[r] for r in reasons),
        "can_report_unavailable": failed_in_a_row >= FAILURES_BEFORE_GIVING_UP,
    }

    audio_service.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = audio_service.UPLOAD_DIR / f"{uuid.uuid4().hex}.jpg"
    path.write_bytes(cleaned)
    small = picture.copy()
    small.thumbnail((DISPLAY_SIDE, DISPLAY_SIDE))
    small.save(display_path(path), "JPEG", quality=85)

    evidence = evidence_service._add_evidence(
        db,
        task_session,
        step_id=step_id,
        type="photo",
        capture_method=capture_method,
        file_path=str(path),
        mime="image/jpeg",
        size_bytes=len(cleaned),
        sha256=digest,
        quality=json.dumps(quality),
        subject=subject,
        source_ref=f"pack:{supplied}" if supplied else None,
        actor="system" if supplied else None,
    )
    if reasons:
        add_audit_log(
            db,
            session_id,
            "photo_rejected",
            f"evidence {evidence.id}: {', '.join(reasons)}",
            actor="system",
            step_id=step_id,
        )
    db.commit()
    _rerun_step(session_id, step_id, db)
    db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())


def _rerun_step(session_id: int, step_id: str | None, db: Session) -> None:
    """A new photo can change the "requires photo" rules of that step's fields."""
    definition = evidence_service._definition(db.get(TaskSession, session_id), db)
    step = next((s for s in definition["steps"] if s["id"] == step_id), None)
    if step:
        rerun(session_id, set(step.get("field_ids", [])), db)


def report_unavailable(
    session_id: int,
    step_id: str,
    reason: str,
    subject: str | None,
    db: Session,
) -> EvidenceRead:
    """The worker could not take a required photo. Keep the reason and what was tried."""
    task_session = evidence_service._open_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    step = next((s for s in definition["steps"] if s["id"] == step_id), None)
    if step is None:
        raise ValueError(f"Step '{step_id}' is not part of this session")

    requirements = step.get("photo_requirements", [])
    if not requirements:
        raise MoveError(422, "invalid_value", "This step does not ask for a photo")
    subjects = [r["subject"] for r in requirements]
    if subject is None and len(subjects) == 1:
        subject = subjects[0]
    if subject not in subjects:
        raise MoveError(
            422,
            "invalid_value",
            "Say which photo could not be taken",
            {"subjects": subjects},
        )
    reason = reason.strip()
    if len(reason) < 5:
        raise MoveError(422, "reason_required", "Please say why (at least 5 letters)")

    for entry in photo_requirements.step_progress(db, session_id, step):
        if entry["subject"] == subject and entry["waived"]:
            raise MoveError(409, "already_recorded", "This was already reported")

    attempts = [
        photo
        for photo in _worker_photos(_photos(session_id, db))
        if photo.step_id == step_id and photo.subject in (subject, None)
    ]
    rejected = sum(1 for photo in attempts if not json.loads(photo.quality)["passed"])
    evidence = evidence_service._add_evidence(
        db,
        task_session,
        step_id=step_id,
        type="exception",
        capture_method="typed",
        content=f"Photo not captured ({subject}): {reason}",
        subject=subject,
    )
    add_audit_log(
        db,
        session_id,
        "photo_unavailable",
        f"{step_id} / {subject}: {reason} ({rejected} rejected attempts)",
        actor=f"worker:{task_session.worker_id}",
        step_id=step_id,
    )
    db.commit()
    _rerun_step(session_id, step_id, db)
    db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())
