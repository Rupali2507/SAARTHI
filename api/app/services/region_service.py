"""Boxes drawn on photos and document pages: the strongest "it is here"."""

import json

from sqlmodel import Session, select

from api.app.models import Evidence, Region, TaskSession
from api.app.schemas.region import RegionCreate, RegionRead
from api.app.services import evidence_service
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log


def _picture(session_id: int, evidence_id: int, db: Session) -> Evidence:
    evidence = db.get(Evidence, evidence_id)
    if not evidence or evidence.task_session_id != session_id:
        raise ValueError("Evidence not found")
    if evidence.type not in ("photo", "document"):
        raise MoveError(422, "invalid_value", "Only photos and documents have regions")
    return evidence


def lines_inside(evidence: Evidence, region: Region) -> list[dict]:
    """OCR lines whose middle falls inside the box."""
    found = []
    for page in json.loads(evidence.ocr or "{}").get("pages", []):
        if page["page"] != region.page:
            continue
        for line in page["lines"]:
            left, top, width, height = line["box"]
            x, y = left + width / 2, top + height / 2
            inside_x = region.left <= x <= region.left + region.width
            if inside_x and region.top <= y <= region.top + region.height:
                found.append(line)
    return found


def _text_inside(evidence: Evidence, region: Region) -> str:
    return " ".join(line["text"] for line in lines_inside(evidence, region))


def _read(evidence: Evidence, region: Region) -> RegionRead:
    return RegionRead(**region.model_dump(), ocr_text=_text_inside(evidence, region))


def add_region(
    session_id: int, evidence_id: int, data: RegionCreate, db: Session
) -> RegionRead:
    task_session = evidence_service._open_session(session_id, db)
    evidence = _picture(session_id, evidence_id, db)
    evidence_service.check_not_replaced(evidence)
    quality = json.loads(evidence.quality or "{}")

    pages = quality.get("page_count", 1)
    if data.page > pages:
        raise MoveError(422, "invalid_value", f"This file has {pages} page(s)")
    bad = quality.get("bad_pages", [])
    if data.page in bad or (evidence.type == "photo" and not quality.get("passed")):
        raise MoveError(
            409, "unreadable_evidence", "This picture failed the quality check"
        )
    if data.left + data.width > 1.001 or data.top + data.height > 1.001:
        raise MoveError(422, "invalid_value", "The box goes outside the picture")
    if data.field_id:
        definition = evidence_service._definition(task_session, db)
        evidence_service._find_field(definition, data.field_id)

    region = Region(evidence_id=evidence.id, **data.model_dump())
    db.add(region)
    db.flush()
    add_audit_log(
        db,
        session_id,
        "region_marked",
        f"region {region.id} on evidence {evidence.id} page {region.page}"
        f" for {region.field_id or 'no field'}",
        actor=f"worker:{task_session.worker_id}",
        step_id=evidence.step_id,
    )
    db.commit()
    db.refresh(region)
    return _read(evidence, region)


def list_regions(session_id: int, evidence_id: int, db: Session) -> list[RegionRead]:
    if not db.get(TaskSession, session_id):
        raise ValueError("Task session not found")
    evidence = _picture(session_id, evidence_id, db)
    query = select(Region).where(Region.evidence_id == evidence_id).order_by(Region.id)
    return [_read(evidence, region) for region in db.exec(query).all()]
