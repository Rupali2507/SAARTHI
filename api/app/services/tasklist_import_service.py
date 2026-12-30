"""Turn a worker's uploaded checklist into an ordered task pack."""

import io
import re
import uuid
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pymupdf
from PIL import Image
from sqlmodel import Session, select

from api.app.models import Evidence, Message, Observation, StepStatus, TaskSession
from api.app.schemas.task_pack import PhotoRequirement, TaskPackSchema, TaskStep
from api.app.services import ocr_service, tasklist_llm
from api.app.services.step_rules import MoveError
from api.app.services.task_pack_service import register_task_pack
from api.app.services.task_session_service import (
    add_audit_log,
    create_task_session,
    get_session_detail,
)

MAX_TASKLIST_BYTES = 15 * 1024 * 1024
MAX_TASKLIST_STEPS = 60
TEXT_TYPES = {"text/plain", "text/markdown", "text/csv"}
IMAGE_TYPES = {"image/jpeg", "image/png"}
NUMBERED_LINE = re.compile(
    r"^\s*(?:step\s*)?\d{1,3}\s*[.)\-:]\s*(.+?)\s*$", re.IGNORECASE
)
BULLET_LINE = re.compile(r"^\s*[-*•‣▪]\s+(.+?)\s*$")
PHOTO_WORDS = re.compile(r"\b(photo|photograph|picture|image|camera)\b", re.IGNORECASE)


def _docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            document = ElementTree.fromstring(archive.read("word/document.xml"))
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError):
        raise MoveError(
            415, "unsupported_media_type", "This Word document could not be read"
        ) from None
    namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    paragraphs = []
    for paragraph in document.findall(".//w:p", namespace):
        text = "".join(
            node.text or "" for node in paragraph.findall(".//w:t", namespace)
        ).strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def _pdf_text(data: bytes) -> str:
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception:  # noqa: BLE001
        raise MoveError(
            415, "unsupported_media_type", "This PDF could not be read"
        ) from None
    with document:
        if document.needs_pass:
            raise MoveError(415, "unsupported_media_type", "This PDF needs a password")
        if not document.page_count:
            raise MoveError(422, "empty_tasklist", "This PDF has no pages")
        if document.page_count > 20:
            raise MoveError(
                413,
                "too_many_pages",
                "Please upload a task list with 20 pages or fewer",
            )
        pieces = []
        for page in document:
            text = page.get_text().strip()
            if not text:
                zoom = min(200 / 72, 2000 / max(page.rect.width, page.rect.height))
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                picture = Image.frombytes(
                    "RGB", (pixmap.width, pixmap.height), pixmap.samples
                )
                text = "\n".join(
                    line["text"] for line in ocr_service.read_picture(picture)
                )
            pieces.append(text)
        return "\n".join(pieces)


def _image_text(data: bytes) -> str:
    try:
        with Image.open(io.BytesIO(data)) as image:
            return "\n".join(line["text"] for line in ocr_service.read_picture(image))
    except Exception as error:
        if isinstance(error, MoveError):
            raise
        raise MoveError(
            415, "unsupported_media_type", "This image could not be read"
        ) from None


def _uploaded_text(filename: str | None, content_type: str | None, data: bytes) -> str:
    if len(data) > MAX_TASKLIST_BYTES:
        raise MoveError(413, "file_too_large", "The upload limit is 15 MB")

    suffix = Path(filename or "").suffix.lower()
    mime = (content_type or "").split(";")[0].strip().lower()
    if suffix == ".pdf" or mime == "application/pdf":
        return _pdf_text(data)
    if (
        suffix == ".docx"
        or mime
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ):
        return _docx_text(data)
    if suffix in {".jpg", ".jpeg", ".png"} or mime in IMAGE_TYPES:
        if mime and mime not in IMAGE_TYPES:
            raise MoveError(
                415, "unsupported_media_type", "Upload a JPG or PNG task list"
            )
        return _image_text(data)
    if suffix in {".txt", ".md", ".csv"} or mime in TEXT_TYPES:
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise MoveError(
                415, "unsupported_media_type", "Text task lists must use UTF-8 encoding"
            ) from None
    raise MoveError(
        415,
        "unsupported_media_type",
        "Upload a PDF, Word, text, Markdown, CSV, JPG, or PNG task list",
    )


def pasted_name(title: str | None) -> str:
    """A file name for a pasted checklist: its title, or a default. Always ends in .txt."""
    name = re.sub(r"[\\/]+", " ", title or "").strip()[:120]
    return f"{name or 'Pasted task list'}.txt"


def _clean_step(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" \t-–—•")
    return text[:500].strip()


def parse_tasklist(text: str, title: str, pack_id: str | None = None) -> TaskPackSchema:
    """Accept numbered or bulleted checklists, with a line-per-step fallback."""
    rows = [line.strip() for line in text.splitlines() if line.strip()]
    if not rows:
        raise MoveError(
            422, "empty_tasklist", "I could not find any task steps in that list"
        )

    marked = any(NUMBERED_LINE.match(row) or BULLET_LINE.match(row) for row in rows)
    step_texts: list[str] = []
    if marked:
        for row in rows:
            match = NUMBERED_LINE.match(row) or BULLET_LINE.match(row)
            if match:
                step_texts.append(_clean_step(match.group(1)))
            elif step_texts and not row.endswith(":"):
                step_texts[-1] = _clean_step(f"{step_texts[-1]} {row}")
    else:
        step_texts = [_clean_step(row) for row in rows]

    step_texts = [step for step in step_texts if len(step) >= 3]
    if not step_texts:
        raise MoveError(
            422, "empty_tasklist", "I could not find any task steps in that file"
        )
    if len(step_texts) > MAX_TASKLIST_STEPS:
        raise MoveError(
            422,
            "too_many_steps",
            f"Please keep task lists to {MAX_TASKLIST_STEPS} steps or fewer",
        )

    steps = []
    for index, instruction in enumerate(step_texts, start=1):
        photo_needed = bool(PHOTO_WORDS.search(instruction))
        steps.append(
            TaskStep(
                id=f"step_{index}",
                instruction=instruction,
                required_evidence_types=["photo"] if photo_needed else [],
                after=[f"step_{index - 1}"] if index > 1 else [],
                photo_requirements=(
                    [PhotoRequirement(subject="Task photo", hint=instruction)]
                    if photo_needed
                    else []
                ),
            )
        )

    clean_title = (
        _clean_step(Path(title or "Uploaded task list").stem) or "Uploaded task list"
    )
    return TaskPackSchema(
        pack_id=pack_id or f"uploaded_{uuid.uuid4().hex[:16]}",
        version=1,
        title=clean_title[:120],
        steps=steps,
        fields=[],
    )


def replace_created_session_tasklist(
    session_id: int,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    db: Session,
):
    task_session = db.get(TaskSession, session_id)
    if not task_session:
        raise ValueError("Task session not found")
    has_evidence = db.exec(
        select(Evidence.id).where(Evidence.task_session_id == session_id)
    ).first()
    has_messages = db.exec(
        select(Message.id).where(Message.task_session_id == session_id)
    ).first()
    has_observations = db.exec(
        select(Observation.id).where(Observation.task_session_id == session_id)
    ).first()
    untouched = (
        task_session.status == "created"
        and not has_evidence
        and not has_messages
        and not has_observations
    )

    title = Path(filename or "Uploaded task list").name
    text = _uploaded_text(filename, content_type, data)
    # A model reads any layout or language. The plain rules are the safe fallback.
    definition = tasklist_llm.understand(text, title, session_id, db)
    read_by = "model" if definition else "rules"
    definition = definition or parse_tasklist(text, title)
    saved_pack = register_task_pack(definition, db)

    if untouched:
        target_session_id = task_session.id
        old_rows = db.exec(
            select(StepStatus).where(StepStatus.task_session_id == target_session_id)
        ).all()
        for row in old_rows:
            db.delete(row)
        # The incoming checklist commonly reuses step IDs such as ``step_1``.
        # Flush deletions before inserting replacement status rows so SQLite
        # does not hit the per-session (task_session_id, step_id) unique key.
        db.flush()
        task_session.task_pack_id = saved_pack.id
        db.add(task_session)
    else:
        # Keep completed or active work intact and start the uploaded checklist
        # in a fresh session for the same worker.
        target = create_task_session(
            task_session.worker_id, definition.pack_id, definition.version, db
        )
        target_session_id = target.id

    for step in definition.steps:
        if untouched:
            db.add(StepStatus(task_session_id=target_session_id, step_id=step.id))
    add_audit_log(
        db,
        target_session_id,
        "tasklist_uploaded",
        f"Loaded {definition.title} with {len(definition.steps)} ordered steps (read by {read_by})",
        actor=f"worker:{task_session.worker_id}",
    )
    db.commit()
    return get_session_detail(target_session_id, db)
