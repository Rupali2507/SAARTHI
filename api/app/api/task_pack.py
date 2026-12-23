from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from api.app.core.database import get_session
from api.app.services.task_pack_loader import load_all_task_packs
from api.app.services.task_pack_service import get_all_task_packs, register_task_pack

router = APIRouter(prefix="/task-packs", tags=["Task Packs"])


@router.post("/load")
def load_and_register_packs(session: Session = Depends(get_session)):
    try:
        task_packs = load_all_task_packs()

        registered = []

        for pack in task_packs:
            saved_pack = register_task_pack(pack, session)

            registered.append(
                {
                    "pack_id": saved_pack.pack_id,
                    "version": saved_pack.version,
                    "title": saved_pack.title,
                }
            )

        return {
            "message": "Task packs loaded successfully",
            "count": len(registered),
            "task_packs": registered,
        }

    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.get("/")
def list_task_packs(session: Session = Depends(get_session)):
    packs = get_all_task_packs(session)

    return [
        {
            "id": pack.id,
            "pack_id": pack.pack_id,
            "version": pack.version,
            "title": pack.title,
        }
        for pack in packs
    ]
