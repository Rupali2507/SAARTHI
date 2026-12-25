from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.schemas.evidence import TranscribeRequest
from api.app.schemas.message import ChatReply, MessageRead, MessageSend
from api.app.services import chat_service
from api.app.services.step_rules import MoveError

router = APIRouter(prefix="/task-sessions/{session_id}/messages", tags=["Chat"])


@router.post("", response_model=ChatReply, status_code=201)
def post_message(
    session_id: int, data: MessageSend, session: Session = Depends(get_session)
):
    try:
        return chat_service.send_message(session_id, data, session)
    except MoveError as error:
        detail = {
            "code": error.code,
            "message": error.message,
            "details": error.details,
        }
        raise HTTPException(status_code=error.status_code, detail=detail)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.get("", response_model=list[MessageRead])
def read_messages(session_id: int, session: Session = Depends(get_session)):
    try:
        return chat_service.list_messages(session_id, session)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

@router.post("/voice", response_model=ChatReply, status_code=201)
def post_voice_message(
    session_id: int, data: TranscribeRequest, session: Session = Depends(get_session)
):
    try:
        return chat_service.send_voice(session_id, data.evidence_id, session,data.lang)
    except MoveError as error:
        detail = {
            "code": error.code,
            "message": error.message,
            "details": error.details,
        }
        raise HTTPException(status_code=error.status_code, detail=detail)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))    
