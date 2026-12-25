"""Can this recording be trusted? Plain measurements; no model decides it.

The thresholds are starting values. Tune them on your own test clips.
"""

import math
import wave
from array import array
from pathlib import Path

MIN_PEAK_DB = -30.0  # quieter than this: too far from the microphone
MAX_CLIPPED = 0.01  # share of samples at the limit
SPEECH_DB = -45.0  # a frame louder than this may be speech
MIN_SPEECH_SECONDS = 0.3
MIN_SNR_DB = 10.0  # loud parts must stand this far above quiet parts
MIN_LOGPROB = -1.0
MAX_NO_SPEECH = 0.6
MIN_WORD_CONFIDENCE = 0.5


def _db(value: float) -> float:
    return round(20 * math.log10(max(value, 1) / 32768), 1)


def measure_audio(path: Path) -> dict:
    """Expects the 16 kHz mono 16-bit WAV made at upload."""
    with wave.open(str(path)) as audio:
        rate = audio.getframerate()
        samples = array("h", audio.readframes(audio.getnframes()))

    size = rate * 30 // 1000  # 30 ms frames
    loudness = sorted(
        _db(math.sqrt(sum(s * s for s in samples[i : i + size]) / size))
        for i in range(0, len(samples) - size + 1, size)
    ) or [_db(0)]
    quiet = loudness[len(loudness) // 10]
    loud = loudness[len(loudness) * 9 // 10]
    clipped = sum(abs(s) >= 32700 for s in samples) / max(len(samples), 1)
    speech = sum(level > SPEECH_DB for level in loudness) * 0.03

    measured = {
        "peak_db": _db(max(map(abs, samples), default=0)),
        "snr_db": round(loud - quiet, 1),
        "clipped": round(clipped, 4),
        "speech_seconds": round(speech, 2),
    }
    reasons = []
    if measured["speech_seconds"] < MIN_SPEECH_SECONDS:
        reasons.append("no_speech")
    elif measured["peak_db"] < MIN_PEAK_DB:
        reasons.append("too_quiet")
    elif measured["snr_db"] < MIN_SNR_DB:
        reasons.append("too_noisy")
    if clipped > MAX_CLIPPED:
        reasons.append("clipped")
    return measured | {"reasons": reasons}


def doubts_about_text(result: dict) -> list[str]:
    """What Whisper itself was unsure about."""
    reasons = []
    if not result.get("text"):
        reasons.append("no_words")
    segments = result.get("segments") or []
    if any(s["no_speech_prob"] > MAX_NO_SPEECH for s in segments):
        reasons.append("probably_not_speech")
    if any(s["avg_logprob"] < MIN_LOGPROB for s in segments):
        reasons.append("low_confidence")
    words = [w["confidence"] for w in result.get("words") or []]
    words = [c for c in words if c is not None]  # Groq gives none
    if words and sum(words) / len(words) < MIN_WORD_CONFIDENCE:
        reasons.append("unsure_words")
    return reasons
