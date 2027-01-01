def start_conflict(client, session_id):
    base = f"/task-sessions/{session_id}"
    client.put(f"{base}/fields/voltage", json={"value": 180, "source_type": "manual"})
    client.post(f"{base}/evidence", json={"content": "voltage 210 V"})
    found = client.post(f"{base}/extract").json()
    other = next(c for c in found if c["status"] == "pending")
    return base, f"{base}/candidates/{other['id']}/decision"


def test_settling_a_conflict_needs_a_reason(client, new_session):
    base, decision = start_conflict(client, new_session["id"])

    response = client.post(decision, json={"action": "reject"})

    assert response.status_code == 422
    assert client.get(f"{base}/validation").json()["contradictions"]


def test_the_reason_is_logged_and_the_conflict_closes(client, new_session):
    base, decision = start_conflict(client, new_session["id"])

    response = client.post(
        decision, json={"action": "reject", "reason": "old note, meter re-read"}
    )

    assert response.status_code == 200
    assert client.get(f"{base}/validation").json()["contradictions"] == []
    log = client.get(f"{base}/timeline").json()
    assert any("old note, meter re-read" in row["description"] for row in log)
