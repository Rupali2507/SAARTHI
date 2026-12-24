from datetime import UTC, datetime

from api.app.models import AuditLog
from api.app.services.audit_chain import GENESIS_HASH, compute_hash, verify_chain


def build_chain(count=3):
    entries = []
    previous = GENESIS_HASH
    for number in range(1, count + 1):
        entry = AuditLog(
            id=number,
            task_session_id=1,
            event_type="step_moved",
            description=f"step_{number}: pending -> active",
            actor="worker:1",
            created_at=datetime(2026, 12, 24, 10, 0, number, 123456, tzinfo=UTC),
            prev_hash=previous,
        )
        entry.entry_hash = compute_hash(entry)
        previous = entry.entry_hash
        entries.append(entry)
    return entries


def test_an_untouched_chain_is_valid():
    assert verify_chain(build_chain()) == {
        "valid": True,
        "entries": 3,
        "broken_at": None,
    }


def test_an_empty_chain_is_valid():
    assert verify_chain([])["valid"] is True


def test_editing_an_entry_is_detected():
    entries = build_chain()
    entries[1].description = "step_2: pending -> captured"
    result = verify_chain(entries)
    assert result["valid"] is False
    assert result["broken_at"] == 2


def test_deleting_an_entry_is_detected():
    entries = build_chain()
    del entries[1]
    result = verify_chain(entries)
    assert result["valid"] is False
    assert result["broken_at"] == 3


def test_the_hash_is_the_same_with_or_without_timezone():
    # SQLite gives datetimes back without a timezone. The hash must not change.
    entry = build_chain(1)[0]
    before = compute_hash(entry)
    entry.created_at = entry.created_at.replace(tzinfo=None)
    assert compute_hash(entry) == before


def test_first_entry_must_start_from_the_genesis_hash():
    entries = build_chain()
    entries[0].prev_hash = "f" * 64
    entries[0].entry_hash = compute_hash(entries[0])
    assert verify_chain(entries)["broken_at"] == 1

def test_changing_the_step_id_is_detected():
    entries = build_chain()
    entries[1].step_id = "step_9"
    assert verify_chain(entries)["broken_at"] == 2

