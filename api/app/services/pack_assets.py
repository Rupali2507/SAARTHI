"""Load the files a task pack supplies (job card, reference photo) as evidence.

They are marked capture_method "pack": reference material, never the worker's own
observation. A missing or broken file is warned about and never stops the session.
"""

import logging
import mimetypes

from sqlmodel import Session

from api.app.models import TaskSession
from api.app.services import (
    audio_service,
    document_service,
    evidence_service,
    ocr_service,
    photo_service,
)
from api.app.services.step_rules import MoveError
from api.app.services.task_pack_loader import PACKS_DIR

logger = logging.getLogger(__name__)


def _save(session_id: int, asset: dict, data: bytes, name: str, db: Session):
    step_id, asset_id = asset.get("step_id"), asset["id"]
    mime = mimetypes.guess_type(name)[0] or ""
    if asset["type"] == "photo":
        return photo_service.save_photo(
            session_id, step_id, mime, data, "pack", None, db, supplied=asset_id
        )
    if asset["type"] == "document":
        return document_service.save_document(
            session_id, step_id, mime, data, name, db, supplied=asset_id
        )
    return audio_service.save_audio(
        session_id, step_id, mime, data, db, supplied=asset_id
    )


def load(session_id: int, db: Session) -> None:
    task_session = db.get(TaskSession, session_id)
    definition = evidence_service._definition(task_session, db)
    root = PACKS_DIR.resolve()

    for asset in definition.get("supplied_assets", []):
        path = (root / asset["file_path"]).resolve()
        problem = None
        if not path.is_relative_to(root) or not path.is_file():
            problem = "file not found"
        else:
            try:
                saved = _save(session_id, asset, path.read_bytes(), path.name, db)
            except MoveError as error:
                db.rollback()
                problem = error.code

        if problem:
            logger.warning("Pack asset %s not attached: %s", asset["id"], problem)
        elif saved.type in ("photo", "document"):
            try:
                ocr_service.run_ocr(session_id, saved.id, db)
            except MoveError:
                pass  # no OCR engine here: the file itself is still attached
