from types import SimpleNamespace

from api.app.services.detectors import contradictions, missing


def field(value="230", status="confirmed", **extra):
    data = {
        "field_id": "voltage",
        "label": "Measured voltage",
        "type": "number",
        "required": True,
        "value": value,
        "status": status,
        "source_type": "manual",
        "evidence_ids": [1],
        "reason": None,
    }
    return SimpleNamespace(**(data | extra))


def finding(value, status="pending", evidence_id=2):
    return {
        "field_id": "voltage",
        "value": value,
        "status": status,
        "evidence_id": evidence_id,
        "extractor": "rule",
    }


def test_a_different_finding_is_a_contradiction_with_both_sources():
    result = contradictions([field()], [finding("210")])

    assert [side["value"] for side in result[0]["sides"]] == ["230", "210"]
    assert [side["evidence_ids"] for side in result[0]["sides"]] == [[1], [2]]


def test_the_same_number_written_differently_agrees():
    assert contradictions([field()], [finding("230.0")]) == []


def test_a_rejected_finding_is_ignored():
    assert contradictions([field()], [finding("210", status="rejected")]) == []


def test_not_observed_but_found_in_evidence():
    result = contradictions([field(None, "not_observed")], [finding("210")])

    assert result[0]["not_observed"] is True


def test_missing_lists_fields_before_skipped_steps():
    step = SimpleNamespace(
        step_id="step_4", state="skipped_with_reason", reason="no notes", photos=[]
    )

    result = missing([field(None, None)], [step])

    assert [item["kind"] for item in result] == ["field", "skipped_step"]


def test_a_conflict_shows_up_in_the_api(client, new_session):
    base = f"/task-sessions/{new_session['id']}"
    client.put(f"{base}/fields/voltage", json={"value": 230, "source_type": "manual"})
    client.post(f"{base}/evidence", json={"content": "voltage 210 V"})
    client.post(f"{base}/extract")

    body = client.get(f"{base}/validation").json()

    assert body["contradictions"][0]["field_id"] == "voltage"
    assert "field" in [item["kind"] for item in body["missing"]]


def test_a_photo_that_is_still_needed_is_listed():
    photo = SimpleNamespace(
        subject="voltage meter", have=0, need=1, met=False, waived=False
    )
    step = SimpleNamespace(step_id="step_2", state="active", photos=[photo])

    result = missing([], [step])

    assert result == [
        {"kind": "photo", "id": "step_2", "detail": "voltage meter (0 of 1)"}
    ]
