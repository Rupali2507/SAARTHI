from api.tests.conftest import fill_fields


def put(client, sid, value, source_type="manual"):
    return client.put(
        f"/task-sessions/{sid}/fields/voltage",
        json={"value": value, "source_type": source_type},
    )


def not_observed(client, sid, reason, field="voltage"):
    return client.post(
        f"/task-sessions/{sid}/fields/{field}/not-observed", json={"reason": reason}
    )


def history(client, sid):
    return client.get(f"/task-sessions/{sid}/fields/voltage/history").json()


def test_steps_say_which_fields_they_collect(new_session):
    assert new_session["steps"][1]["field_ids"] == ["voltage"]


def test_a_typed_value_is_confirmed_and_has_evidence(client, new_session):
    saved = put(client, new_session["id"], 230).json()
    assert saved["status"] == "confirmed"
    evidence = client.get(f"/evidence/{saved['evidence_ids'][0]}").json()
    assert evidence["content"] == "230"
    assert evidence["step_id"] == "step_2"
    assert len(evidence["sha256"]) == 64


def test_a_voice_value_is_unverified(client, new_session):
    assert put(client, new_session["id"], 230, "voice").json()["status"] == "unverified"


def test_a_correction_keeps_the_old_value(client, new_session):
    sid = new_session["id"]
    first = put(client, sid, 220).json()
    second = put(client, sid, 225).json()

    assert [(v["value"], v["superseded"]) for v in history(client, sid)] == [
        ("225", False),
        ("220", True),
    ]
    newest = client.get(f"/evidence/{second['evidence_ids'][0]}").json()
    assert newest["supersedes_id"] == first["evidence_ids"][0]


def test_not_observed_then_observed(client, new_session):
    sid = new_session["id"]
    marked = not_observed(client, sid, "Meter is not available").json()
    assert marked["value"] is None
    assert marked["status"] == "not_observed"

    assert put(client, sid, 231).json()["version"] == 2
    assert [v["status"] for v in history(client, sid)] == ["confirmed", "not_observed"]


def test_not_observed_needs_a_real_reason(client, new_session):
    response = not_observed(client, new_session["id"], "  no ")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "reason_required"


def test_notes_are_stored_and_filtered(client, new_session):
    sid = new_session["id"]
    url = f"/task-sessions/{sid}/evidence"
    created = client.post(url, json={"step_id": "step_1", "content": "Scratched"})
    assert created.status_code == 201
    put(client, sid, 230)

    assert len(client.get(url).json()) == 2
    assert [e["type"] for e in client.get(url + "?step_id=step_1").json()] == ["note"]
    assert [e["step_id"] for e in client.get(url + "?type=form").json()] == ["step_2"]


def test_bad_requests_save_nothing(client, new_session):
    sid = new_session["id"]
    url = f"/task-sessions/{sid}/evidence"
    assert put(client, sid, "lots").status_code == 422
    assert not_observed(client, sid, "no idea", field="colour").status_code == 404
    assert (
        client.post(url, json={"step_id": "step_9", "content": "x"}).status_code == 404
    )
    assert client.get(url).json() == []


def test_the_audit_chain_stays_valid(client, new_session):
    sid = new_session["id"]
    put(client, sid, 220)
    put(client, sid, 225)
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"] is True


def test_submitted_sessions_are_closed(client, new_session):
    sid = new_session["id"]
    fill_fields(client, sid)
    for step in ("step_1", "step_2", "step_3"):
        for state in ("active", "captured"):
            client.post(
                f"/task-sessions/{sid}/steps/{step}/move", json={"state": state}
            )
    client.post(f"/task-sessions/{sid}/submit")

    assert not_observed(client, sid, "too late").status_code == 409
    response = client.post(f"/task-sessions/{sid}/evidence", json={"content": "late"})
    assert response.status_code == 409
