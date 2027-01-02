from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlmodel import Session

from api.app.api.evidence import _run
from api.app.core.database import get_session
from api.app.schemas.message import MessageRead
from api.app.services import chat_service, extraction_service, review_service

router = APIRouter(prefix="/task-sessions/{session_id}", tags=["Extraction"])


class Decision(BaseModel):
    action: Literal["accept", "edit", "reject"]
    value: str | None = None  # only for edit
    reason: str | None = None  # needed when it differs from the recorded value


@router.post("/extract")
def extract_values(session_id: int, session: Session = Depends(get_session)):
    return _run(extraction_service.extract, session_id, session)


@router.get("/candidates")
def read_candidates(session_id: int, session: Session = Depends(get_session)):
    return _run(extraction_service.list_candidates, session_id, session)


@router.post("/candidates/{candidate_id}/decision")
def decide_candidate(
    session_id: int,
    candidate_id: int,
    data: Decision,
    session: Session = Depends(get_session),
):
    return _run(
        review_service.decide,
        session_id,
        candidate_id,
        data.action,
        data.value,
        session,
        data.reason,
    )


@router.get("/gaps")
def read_gaps(
    session_id: int,
    lang: Literal["en", "hi"] = "en",
    session: Session = Depends(get_session),
):
    return _run(review_service.gaps, session_id, lang, session)


@router.post("/gaps/ask", response_model=MessageRead, status_code=201)
def ask_gaps(
    session_id: int,
    lang: Literal["en", "hi"] = "en",
    session: Session = Depends(get_session),
):
    """The copilot says in the chat what is left to check or still missing."""
    return _run(chat_service.ask_gaps, session_id, lang, session)


class Resolution(BaseModel):
    value: str
    reason: str


@router.post("/contradictions/{field_id}/resolve")
def resolve_contradiction(
    session_id: int,
    field_id: str,
    data: Resolution,
    session: Session = Depends(get_session),
):
    return _run(
        review_service.resolve, session_id, field_id, data.value, data.reason, session
    )


class ObservationResolution(BaseModel):
    key: str
    keep: Literal["said", "seen"]
    reason: str


@router.post("/observation-conflicts/resolve")
def resolve_observation_conflict(
    session_id: int,
    data: ObservationResolution,
    session: Session = Depends(get_session),
):
    return _run(
        review_service.resolve_observation,
        session_id,
        data.key,
        data.keep,
        data.reason,
        session,
    )
