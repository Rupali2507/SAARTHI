"""Tamper-evident audit log.

Every entry stores a hash of its own content plus the hash of the entry before it
(in the same session). If anyone edits or deletes an old entry, every hash after it
stops matching, and verify_chain() points at the first broken entry.
"""

import hashlib
import json

GENESIS_HASH = "0" * 64


def timestamp_text(moment) -> str:
    """Same text before and after a trip through SQLite (which drops the timezone)."""
    return moment.replace(tzinfo=None).isoformat(timespec="microseconds")


def compute_hash(entry) -> str:
    content = {
        "task_session_id": entry.task_session_id,
        "event_type": entry.event_type,
        "description": entry.description,
        "actor": entry.actor,
        "created_at": timestamp_text(entry.created_at),
        "prev_hash": entry.prev_hash,
        
    }
    # Added only when set, so older entries still verify.
    if entry.step_id is not None:
        content["step_id"] = entry.step_id
    text = json.dumps(
        content, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_chain(entries) -> dict:
    """Check entries (oldest first). Returns whether the chain is intact."""
    expected_prev = GENESIS_HASH
    for entry in entries:
        if entry.prev_hash != expected_prev or entry.entry_hash != compute_hash(entry):
            return {"valid": False, "entries": len(entries), "broken_at": entry.id}
        expected_prev = entry.entry_hash
    return {"valid": True, "entries": len(entries), "broken_at": None}
