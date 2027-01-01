def check(client, session_id):
    return client.get(f"/task-sessions/{session_id}/validation").json()


def set_voltage(client, session_id, value):
    response = client.put(
        f"/task-sessions/{session_id}/fields/voltage",
        json={"value": value, "source_type": "manual"},
    )
    assert response.status_code == 200, response.text


def test_no_value_cannot_be_evaluated(client, new_session):
    body = check(client, new_session["id"])

    assert body["summary"] == {"pass": 0, "fail": 0, "cannot_evaluate": 1}


def test_low_voltage_fails_and_a_correction_passes(client, new_session):
    session_id = new_session["id"]

    set_voltage(client, session_id, 180)
    rule = check(client, session_id)["rules"][0]
    assert rule["result"] == "fail"
    assert rule["value"] == "180"
    assert rule["evidence_ids"]
    assert check(client, session_id)["calculations"][0]["result"] == 50.0
    set_voltage(client, session_id, 230)
    assert check(client, session_id)["rules"][0]["result"] == "pass"


def test_unknown_session_is_not_found(client):
    assert client.get("/task-sessions/999/validation").status_code == 404
