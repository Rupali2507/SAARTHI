"""Hide faces or house numbers in a photo.

The blurred copy is a new evidence row that replaces the old one. The unblurred files
are deleted, because keeping them would defeat the purpose. The old row and its hash
stay, so the record shows that a photo was there and was blurred.
"""

import hashlib
import io
import uuid
from pathlib import Path

from PIL import Image
from sqlmodel import Session, delete, select

from api.app.models import CandidateValue, Evidence, Region
from api.app.schemas.evidence import EvidenceRead
from api.app.schemas.region import Box
from api.app.services import audio_service, evidence_service, photo_service
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

BLOCKS = 6  # across the longer side of a box: far too few to recognise anything


def pixelate(picture: Image.Image, box: Box) -> None:
    """Replace one box of the picture with a few large squares, in place."""
    area = (
        int(box.left * picture.width),
        int(box.top * picture.height),
        min(picture.width, round((box.left + box.width) * picture.width)),
        min(picture.height, round((box.top + box.height) * picture.height)),
    )
    part = picture.crop(area)
    block = max(part.size) / BLOCKS
    size = (max(1, round(part.width / block)), max(1, round(part.height / block)))
    small = part.resize(size, Image.Resampling.BOX)
    picture.paste(small.resize(part.size, Image.Resampling.NEAREST), area)


def blur(
    session_id: int, evidence_id: int, boxes: list[Box], db: Session
) -> EvidenceRead:
    task_session = evidence_service._open_session(session_id, db)
    old = db.get(Evidence, evidence_id)
    if not old or old.task_session_id != session_id:
        raise ValueError("Evidence not found")
    if old.type != "photo" or old.capture_method == "pack":
        raise MoveError(422, "invalid_value", "Only your own photos can be blurred")
    evidence_service.check_not_replaced(old)
    if any(b.left + b.width > 1.001 or b.top + b.height > 1.001 for b in boxes):
        raise MoveError(422, "invalid_value", "The box goes outside the picture")

    original = Path(old.file_path)
    with Image.open(original) as opened:
        picture = opened.convert("RGB")
    for box in boxes:
        pixelate(picture, box)
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=95)
    data = buffer.getvalue()

    audio_service.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = audio_service.UPLOAD_DIR / f"{uuid.uuid4().hex}.jpg"
    path.write_bytes(data)
    small = picture.copy()
    small.thumbnail((photo_service.DISPLAY_SIDE, photo_service.DISPLAY_SIDE))
    small.save(photo_service.display_path(path), "JPEG", quality=85)

    # The quality result stays: it describes the photo the worker actually took.
    new = evidence_service._add_evidence(
        db,
        task_session,
        step_id=old.step_id,
        type="photo",
        capture_method=old.capture_method,
        file_path=str(path),
        mime="image/jpeg",
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        quality=old.quality,
        subject=old.subject,
        supersedes_id=old.id,
    )
    for region in db.exec(select(Region).where(Region.evidence_id == old.id)).all():
        copy = region.model_dump(exclude={"id", "evidence_id"})
        db.add(Region(evidence_id=new.id, **copy))

    # Text and description were read from the unblurred picture, so they go too.
    old.file_path = None
    db.exec(delete(CandidateValue).where(CandidateValue.evidence_id == old.id))
    old.ocr = None
    old.description = None
    db.add(old)
    add_audit_log(
        db,
        session_id,
        "evidence_blurred",
        f"evidence {new.id} replaces {old.id} ({len(boxes)} boxes);"
        " unblurred files deleted",
        actor=f"worker:{task_session.worker_id}",
        step_id=old.step_id,
    )
    db.commit()
    db.refresh(new)

    original.unlink(missing_ok=True)
    photo_service.display_path(original).unlink(missing_ok=True)
    return EvidenceRead(**new.model_dump())
