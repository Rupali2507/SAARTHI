from scripts.eval_extraction import score


def post_note(client, sid, text):
    client.post(f"/task-sessions/{sid}/evidence", json={"content": text})
    return client.post(f"/task-sessions/{sid}/extract").json()


def decide(client, sid, candidate_id, **body):
    url = f"/task-sessions/{sid}/candidates/{candidate_id}/decision"
    return client.post(url, json=body)


def voltage(client, sid):
    fields = client.get(f"/task-sessions/{sid}/fields").json()
    return next(f for f in fields if f["field_id"] == "voltage")


def test_accept_confirms_the_value_and_keeps_its_source(client, new_session):
    sid = new_session["id"]
    found = post_note(client, sid, "voltage 230 V")[0]
    assert voltage(client, sid)["value"] is None  # nothing changes before a decision

    assert decide(client, sid, found["id"], action="accept").status_code == 200
    field = voltage(client, sid)
    assert (field["value"], field["status"]) == ("230", "confirmed")
    assert found["evidence_id"] in field["evidence_ids"]
    again = client.post(f"/task-sessions/{sid}/extract").json()
    assert [c["status"] for c in again] == ["accepted"]
    assert decide(client, sid, found["id"], action="reject").status_code == 409


def test_edit_saves_the_workers_value(client, new_session):
    sid = new_session["id"]
    found = post_note(client, sid, "voltage 230 V")[0]
    assert decide(client, sid, found["id"], action="edit").status_code == 422
    body = {"action": "edit", "value": "233"}
    assert decide(client, sid, found["id"], **body).status_code == 200
    assert voltage(client, sid)["value"] == "233"


def test_a_bad_edit_leaves_the_candidate_open(client, new_session):
    sid = new_session["id"]
    found = post_note(client, sid, "voltage 230 V")[0]
    body = {"action": "edit", "value": "lots"}
    assert decide(client, sid, found["id"], **body).status_code == 422
    candidates = client.get(f"/task-sessions/{sid}/candidates").json()
    assert candidates[0]["status"] == "pending"


def test_reject_changes_nothing_and_stays_rejected(client, new_session):
    sid = new_session["id"]
    found = post_note(client, sid, "voltage 230 V")[0]
    assert decide(client, sid, found["id"], action="reject").status_code == 200
    assert voltage(client, sid)["value"] is None
    again = client.post(f"/task-sessions/{sid}/extract").json()
    assert [c["status"] for c in again] == ["rejected"]
    assert client.get(f"/task-sessions/{sid}/audit/verify").json()["valid"] is True


def test_gaps_name_every_empty_field(client, new_session):
    sid = new_session["id"]
    post_note(client, sid, "voltage 230 V")
    gaps = client.get(f"/task-sessions/{sid}/gaps").json()
    by_field = {g["field_id"]: g for g in gaps}
    assert set(by_field) == {"equipment_id", "voltage", "condition"}
    assert "check it" in by_field["voltage"]["question"]
    assert "I still need" in by_field["condition"]["question"]
    hindi = client.get(f"/task-sessions/{sid}/gaps?lang=hi").json()
    assert "चाहिए" in hindi[0]["question"]


def test_the_score_counts_invented_values():
    fields = {"voltage": {"type": "number"}}
    run = {"id": "r", "sources": ["voltage 230 V"], "truth": {"voltage": "230"}}
    counts, mistakes = score([(run, [("voltage", "999")])], fields)
    assert counts["number"] == {"right": 0, "proposed": 1, "expected": 1, "invented": 1}
    assert len(mistakes) == 2
