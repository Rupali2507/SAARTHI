"""Speech to text: hosted Whisper on Groq, with faster-whisper on this computer as the fallback."""

import json
import logging
import os
import threading
import time
from functools import lru_cache
from pathlib import Path

import httpx
from sqlmodel import Session

from api.app.models import Evidence
from api.app.schemas.evidence import EvidenceRead
from api.app.services import audio_service, evidence_service, quality, speech_terms
from api.app.services.metrics_service import record_call
from api.app.services.step_rules import MoveError
from api.app.services.task_session_service import add_audit_log

# One transcription at a time: two at once could run a small laptop out of memory.
_lock = threading.Lock()
logger = logging.getLogger(__name__)
GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


@lru_cache(maxsize=1)
def _load_model():
    """Loaded on first use (the first run downloads it), then kept in memory."""
    from faster_whisper import WhisperModel

    size = os.getenv("WHISPER_MODEL", "small")
    return WhisperModel(size, device="cpu", compute_type="int8")


def _word(word: str, start: float, end: float, confidence: float | None) -> dict:
    return {
        "word": word.strip(),
        "start": round(float(start), 2),
        "end": round(float(end), 2),
        "confidence": confidence,
    }


def _segment(avg_logprob: float, no_speech_prob: float) -> dict:
    """Whisper's own doubt about a stretch of audio. The noise gate uses it."""
    return {
        "avg_logprob": round(float(avg_logprob), 3),
        "no_speech_prob": round(float(no_speech_prob), 3),
    }


def run_local(path: Path, prompt: str | None = None) -> dict:
    """On this computer. Works offline and gives a confidence for every word."""
    size = os.getenv("WHISPER_MODEL", "small")
    segments, info = _load_model().transcribe(
        str(path), word_timestamps=True, vad_filter=True, initial_prompt=prompt
    )
    words, texts, parts = [], [], []
    for segment in segments:  # the work happens while we loop
        texts.append(segment.text.strip())
        parts.append(_segment(segment.avg_logprob, segment.no_speech_prob))
        words += [
            _word(w.word, w.start, w.end, round(float(w.probability), 3))
            for w in segment.words or []
        ]
    return {
        "text": " ".join(texts).strip(),
        "language": info.language,
        "provider": "local",
        "model": size,
        "words": words,
        "segments": parts,
    }


def run_groq(path: Path, prompt: str | None = None) -> dict:
    """Hosted Whisper. The audio leaves this computer. No per-word confidence."""
    model = os.getenv("STT_MODEL", "whisper-large-v3")
    key = os.getenv("STT_API_KEY") or os.getenv("LLM_API_KEY")
    data = {
        "model": model,
        "response_format": "verbose_json",
        "temperature": "0",
        "timestamp_granularities[]": ["word", "segment"],
    }
    if prompt:
        data["prompt"] = prompt
    with path.open("rb") as audio:
        response = httpx.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {key}"},
            data=data,
            files={"file": (path.name, audio, "audio/wav")},
            timeout=30,
        )
    response.raise_for_status()
    body = response.json()
    language = str(body.get("language", "")).lower()
    return {
        "text": body["text"].strip(),
        "language": {"english": "en", "hindi": "hi"}.get(language, language),
        "provider": "groq",
        "model": model,
        "words": [
            _word(w["word"], w["start"], w["end"], None)
            for w in body.get("words") or []
        ],
        "segments": [
            _segment(x["avg_logprob"], x["no_speech_prob"])
            for x in body.get("segments") or []
        ],
    }


def run_whisper(path: Path, prompt: str | None = None) -> dict:
    """Groq when STT_PROVIDER=groq, and this computer if that call fails."""
    if os.getenv("STT_PROVIDER", "local") != "groq":
        return run_local(path, prompt)
    try:
        return run_groq(path, prompt)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        logger.warning("Hosted transcription failed: %s", type(error).__name__)
        return run_local(path, prompt) | {"fallback_from": "groq"}


def _checked_transcript(original: Path, prompt: str | None = None) -> dict:
    """Measure first. A bad recording is never given to Whisper to guess from."""
    path = audio_service.wav_path(original)
    audio = quality.measure_audio(path)
    reasons = audio.pop("reasons")
    if reasons:
        result = {"text": "", "language": "", "provider": "none", "model": "none"}
    else:
        with _lock:
            result = run_whisper(path, prompt)
        result["terms_used"] = bool(prompt)
        reasons = quality.doubts_about_text(result)
    result["quality"] = audio | {"passed": not reasons, "reasons": reasons}
    return result


def transcribe(session_id: int, evidence_id: int, db: Session) -> EvidenceRead:
    task_session = evidence_service._open_session(session_id, db)
    evidence = db.get(Evidence, evidence_id)
    if not evidence or evidence.task_session_id != session_id:
        raise ValueError("Evidence not found")
    if evidence.type != "audio":
        raise MoveError(422, "invalid_value", "Only audio can be transcribed")

    if evidence.transcript is None:  # written once, never replaced
        prompt = None
        if speech_terms.terms_enabled():
            prompt = speech_terms.terms_prompt(
                evidence_service._definition(task_session, db)
            )
        started = time.perf_counter()
        try:
            result = _checked_transcript(Path(evidence.file_path), prompt)
        except Exception as error:  # missing model, no memory, damaged file
            raise MoveError(
                503,
                "stt_unavailable",
                "Could not transcribe. Please type your answer.",
                {"error": type(error).__name__},
            ) from error
        evidence.transcript = json.dumps(result, ensure_ascii=False)
        db.add(evidence)
        add_audit_log(
            db,
            session_id,
            "audio_transcribed",
            f"evidence {evidence.id}: {result['text']}",
            actor=f"worker:{task_session.worker_id}",
            step_id=evidence.step_id,
        )
        db.commit()
        # The speech time for the latency report (kind "speech").
        record_call(
            db,
            kind="speech",
            name=f"{result.get('provider', 'none')}:{result.get('model', 'none')}",
            duration_ms=(time.perf_counter() - started) * 1000,
            task_session_id=session_id,
            input_size=evidence.size_bytes or 0,
        )
        db.refresh(evidence)
    return EvidenceRead(**evidence.model_dump())
