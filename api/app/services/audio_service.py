"""Store a voice recording as evidence: the original file plus a WAV for Whisper."""

import hashlib
import os
import subprocess
import uuid
from pathlib import Path

from sqlmodel import Session, select

from api.app.models import Evidence
from api.app.schemas.evidence import EvidenceRead
from api.app.services import evidence_service
from api.app.services.step_rules import MoveError

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
MAX_BYTES = 15 * 1024 * 1024
MAX_SECONDS = 60

# Accepted types: (file ending, ffmpeg input format). Android Chrome records webm
# and iPhone Safari records mp4.
FORMATS = {
    "audio/webm": (".webm", "matroska"),
    "audio/mp4": (".mp4", "mp4"),
    "audio/ogg": (".ogg", "ogg"),
    "audio/mpeg": (".mp3", "mp3"),
    "audio/wav": (".wav", "wav"),
    "audio/x-wav": (".wav", "wav"),
}


def sniff_mime(data: bytes) -> str | None:
    """Work out the audio type from the file's first bytes.

    Some browsers label a recording with an empty type or "video/webm", so the
    label alone cannot be trusted. Only real audio containers are recognised.
    """
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "audio/webm"
    if data[:4] == b"OggS":
        return "audio/ogg"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav"
    if data[4:8] == b"ftyp":
        return "audio/mp4"
    if data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    return None


def wav_path(original: Path) -> Path:
    return original.with_name(original.stem + ".16k.wav")


def _convert(source: Path, input_format: str) -> None:
    """16 kHz mono WAV. Naming the input format stops ffmpeg from guessing."""
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
    command += ["-f", input_format, "-i", str(source), "-t", str(MAX_SECONDS)]
    command += ["-vn", "-ar", "16000", "-ac", "1", str(wav_path(source))]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=30)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as problem:
        print("ffmpeg could not read the recording:", getattr(problem, "stderr", b""))
        source.unlink(missing_ok=True)
        wav_path(source).unlink(missing_ok=True)
        raise MoveError(
            415, "unsupported_media_type", "This audio file could not be read"
        )


def save_audio(
    session_id: int,
    step_id: str | None,
    content_type: str | None,
    data: bytes,
    db: Session,
    supplied: str | None = None,  # pack asset id; only the server sets this
) -> EvidenceRead:
    task_session = evidence_service._open_session(session_id, db)
    definition = evidence_service._definition(task_session, db)
    if step_id and step_id not in {s["id"] for s in definition["steps"]}:
        raise ValueError(f"Step '{step_id}' is not part of this session")

    # Browsers send e.g. "audio/webm;codecs=opus".
    mime = (content_type or "").split(";")[0].strip().lower()
    # The file's own bytes beat the browser's label, which is sometimes wrong.
    mime = sniff_mime(data) or mime
    if mime not in FORMATS:
        raise MoveError(415, "unsupported_media_type", "Please send an audio file")
    if not data:
        raise MoveError(422, "invalid_value", "The recording is empty")
    if len(data) > MAX_BYTES:
        raise MoveError(413, "file_too_large", "The limit is 15 MB")

    digest = hashlib.sha256(data).hexdigest()
    duplicate = db.exec(
        select(Evidence).where(
            Evidence.task_session_id == session_id, Evidence.sha256 == digest
        )
    ).first()
    if duplicate:
        raise MoveError(
            409,
            "duplicate_file",
            "This recording was already uploaded",
            {"evidence_id": duplicate.id},
        )

    ending, input_format = FORMATS[mime]
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ending}"  # never the client's file name
    path.write_bytes(data)
    _convert(path, input_format)

    evidence = evidence_service._add_evidence(
        db,
        task_session,
        step_id=step_id,
        type="audio",
        capture_method="pack" if supplied else "microphone",
        source_ref=f"pack:{supplied}" if supplied else None,
        actor="system" if supplied else None,
        file_path=str(path),
        mime=mime,
        size_bytes=len(data),
        sha256=digest,
    )
    db.commit()
    db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())
