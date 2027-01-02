from api.tests.conftest import fill_fields


def readiness_of(client, session_id):
    return client.get(f"/task-sessions/{session_id}/validation").json()["readiness"]


def test_a_new_session_is_incomplete(client, new_session):
    result = readiness_of(client, new_session["id"])

    assert result["status"] == "Incomplete"
    assert result["confirmed_percent"] == 0


def test_a_failed_rule_is_an_open_issue(client, new_session):
    session_id = new_session["id"]
    fill_fields(client, session_id)
    client.put(
        f"/task-sessions/{session_id}/fields/voltage",
        json={"value": 180, "source_type": "manual"},
    )

    result = readiness_of(client, session_id)

    assert result["status"] == "Complete with open issues"
    assert result["issues"]["failed_rules"] == 1


def test_everything_confirmed_is_complete_for_review(client, new_session):
    session_id = new_session["id"]
    fill_fields(client, session_id)
    client.put(
        f"/task-sessions/{session_id}/fields/voltage",
        json={"value": 230, "source_type": "manual"},
    )

    result = readiness_of(client, session_id)

    assert result["status"] == "Complete for review"
    assert result["confirmed_percent"] == 100
