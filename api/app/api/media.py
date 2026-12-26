"""Actions on photos and documents: mark a region, describe a photo."""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from api.app.api.evidence import _run
from api.app.core.database import get_session
from api.app.schemas.evidence import EvidenceRead
from api.app.schemas.region import RegionCreate, RegionRead
from api.app.services import region_service, vision_service

router = APIRouter(
    prefix="/task-sessions/{session_id}/evidence/{evidence_id}", tags=["Media"]
)


@router.post("/regions", response_model=RegionRead, status_code=201)
def mark_region(
    session_id: int,
    evidence_id: int,
    data: RegionCreate,
    session: Session = Depends(get_session),
):
    return _run(region_service.add_region, session_id, evidence_id, data, session)


@router.get("/regions", response_model=list[RegionRead])
def read_regions(
    session_id: int, evidence_id: int, session: Session = Depends(get_session)
):
    return _run(region_service.list_regions, session_id, evidence_id, session)


@router.post("/describe", response_model=EvidenceRead)
def describe_photo(
    session_id: int, evidence_id: int, session: Session = Depends(get_session)
):
    return _run(vision_service.describe, session_id, evidence_id, session)
