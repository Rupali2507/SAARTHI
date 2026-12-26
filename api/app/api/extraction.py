from fastapi import APIRouter, Depends
from sqlmodel import Session

from api.app.api.evidence import _run
from api.app.core.database import get_session
from api.app.services import extraction_service

router = APIRouter(prefix="/task-sessions/{session_id}", tags=["Extraction"])


@router.post("/extract")
def extract_values(session_id: int, session: Session = Depends(get_session)):
    return _run(extraction_service.extract, session_id, session)


@router.get("/candidates")
def read_candidates(session_id: int, session: Session = Depends(get_session)):
    return _run(extraction_service.list_candidates, session_id, session)
