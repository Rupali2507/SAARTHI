from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.models import Evidence
from api.app.schemas.evidence import (
    EvidenceRead,
    NoteCreate,
    NotObserved,
    ObservationRead,
    PhotoException,
    TranscribeRequest,
)
from api.app.schemas.task_session import FieldRead
from api.app.services import (
    audio_service,
    document_service,
    evidence_service,
    ocr_service,
    photo_service,
    transcribe_service,
)
from api.app.services.step_rules import MoveError

router = APIRouter(tags=["Evidence"])


def _run(action, *args):
    """Turn service errors into HTTP errors."""
    try:
        return action(*args)
    except MoveError as error:
        detail = {
            "code": error.code,
            "message": error.message,
            "details": error.details,
        }
        raise HTTPException(status_code=error.status_code, detail=detail)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.post(
    "/task-sessions/{session_id}/evidence", response_model=EvidenceRead, status_code=201
)
def create_evidence(
    session_id: int, data: NoteCreate, session: Session = Depends(get_session)
):
    return _run(evidence_service.add_note, session_id, data, session)


@router.get("/task-sessions/{session_id}/evidence", response_model=list[EvidenceRead])
def read_session_evidence(
    session_id: int,
    step_id: str | None = None,
    type: str | None = None,
    session: Session = Depends(get_session),
):
    return _run(evidence_service.list_evidence, session_id, step_id, type, session)


@router.get("/evidence/{evidence_id}", response_model=EvidenceRead)
def read_evidence(evidence_id: int, session: Session = Depends(get_session)):
    return _run(evidence_service.get_evidence, evidence_id, session)


@router.post(
    "/task-sessions/{session_id}/fields/{field_id}/not-observed",
    response_model=FieldRead,
)
def field_not_observed(
    session_id: int,
    field_id: str,
    data: NotObserved,
    session: Session = Depends(get_session),
):
    return _run(
        evidence_service.mark_not_observed, session_id, field_id, data.reason, session
    )


@router.get(
    "/task-sessions/{session_id}/fields/{field_id}/history",
    response_model=list[ObservationRead],
)
def field_history(
    session_id: int, field_id: str, session: Session = Depends(get_session)
):
    return _run(evidence_service.get_history, session_id, field_id, session)


@router.post(
    "/task-sessions/{session_id}/evidence/upload",
    response_model=EvidenceRead,
    status_code=201,
)
def upload_file(
    session_id: int,
    file: UploadFile = File(...),
    step_id: str | None = Form(None),
    capture_method: str | None = Form(None),  # photos only: camera or gallery
    kind: str | None = Form(
        None
    ),  # "document" for a JPG or PNG that is a page, not a photo
    subject: str | None = Form(None),
    session: Session = Depends(get_session),
):
    """One endpoint for recordings, photos and documents; the content type decides."""
    if kind not in (None, "photo", "document"):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_value",
                "message": "kind: photo or document",
                "details": {},
            },
        )
    # Read one byte past the limit, so a huge file is never fully loaded.
    data = file.file.read(audio_service.MAX_BYTES + 1)
    content_type = (file.content_type or "").lower()
    if kind == "document" or content_type == "application/pdf":
        return _run(
            document_service.save_document,
            session_id,
            step_id,
            content_type,
            data,
            file.filename,
            session,
        )
    if content_type.startswith("image/"):
        return _run(
            photo_service.save_photo,
            session_id,
            step_id,
            file.content_type,
            data,
            capture_method or "camera",
            subject,
            session,
        )
    return _run(
        audio_service.save_audio,
        session_id,
        step_id,
        file.content_type,
        data,
        session,
    )


@router.get("/evidence/{evidence_id}/file")
def read_evidence_file(
    evidence_id: int,
    display: bool = False,  # the smaller copy of a photo
    page: int | None = None,
    session: Session = Depends(get_session),
):
    evidence = session.get(Evidence, evidence_id)
    if not evidence or not evidence.file_path:
        raise HTTPException(status_code=404, detail="This evidence has no file")
    path = Path(evidence.file_path)
    if display and evidence.type == "photo":
        path = photo_service.display_path(path)
    if page is not None:
        if evidence.type != "document":
            raise HTTPException(status_code=404, detail="Only documents have pages")
        path = document_service.page_path(path, page)
        if not path.exists():
            raise HTTPException(
                status_code=404, detail="This document has no such page"
            )
        return FileResponse(path, media_type="image/jpeg")
    return FileResponse(path, media_type=evidence.mime)


@router.post("/task-sessions/{session_id}/transcribe", response_model=EvidenceRead)
def transcribe_audio(
    session_id: int,
    data: TranscribeRequest,
    session: Session = Depends(get_session),
):
    return _run(transcribe_service.transcribe, session_id, data.evidence_id, session)


@router.post(
    "/task-sessions/{session_id}/steps/{step_id}/photo-exception",
    response_model=EvidenceRead,
    status_code=201,
)
def photo_exception(
    session_id: int,
    step_id: str,
    data: PhotoException,
    session: Session = Depends(get_session),
):
    """The worker could not take a required photo. The reason lets the step be completed."""
    return _run(
        photo_service.report_unavailable,
        session_id,
        step_id,
        data.reason,
        data.subject,
        session,
    )


@router.post(
    "/task-sessions/{session_id}/evidence/{evidence_id}/ocr",
    response_model=EvidenceRead,
)
def read_text(
    session_id: int, evidence_id: int, session: Session = Depends(get_session)
):
    return _run(ocr_service.run_ocr, session_id, evidence_id, session)
