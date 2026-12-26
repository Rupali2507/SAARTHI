import pytest

from api.app.services import extraction_service, extractors
from api.app.services.step_rules import MoveError

VOLTAGE = {"id": "voltage", "label": "Measured voltage", "type": "number", "unit": "V"}
PACK = {"fields": [VOLTAGE]}


def test_rules_find_a_value_only_when_clear():
    assert extractors.find(VOLTAGE, PACK, "voltage 230 V") == "230"
    assert extractors.find(VOLTAGE, PACK, "voltage 230 or 240") is None
    assert extractors.find(VOLTAGE, PACK, "voltage 5 bar") is None
    assert extractors.find(VOLTAGE, PACK, "room 12") is None


def test_the_guard_blocks_an_invented_value():
    with pytest.raises(MoveError):
        extraction_service.save_candidate(
            None, VOLTAGE, None, "250", "voltage 230 V", "voltage 230 V", "llm"
        )


def test_a_note_becomes_a_candidate_with_its_source(client, new_session):
    base = f"/task-sessions/{new_session['id']}"
    note = client.post(f"{base}/evidence", json={"content": "voltage 230 V"}).json()
    client.post(f"{base}/extract")
    again = client.post(f"{base}/extract").json()
    assert [(c["field_id"], c["value"], c["evidence_id"]) for c in again] == [
        ("voltage", "230", note["id"])
    ]
    assert again[0]["quote"] == "voltage 230 V"
