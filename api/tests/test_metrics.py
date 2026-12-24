from api.app.services.metrics_service import percentile


def test_percentile_picks_the_value_95_percent_of_calls_stay_under():
    values = list(range(1, 101))  # 1..100
    assert percentile(values, 0.95) == 95
    assert percentile([7], 0.95) == 7
    assert percentile([], 0.95) == 0.0


def test_every_response_says_how_long_it_took(client):
    response = client.get("/health")
    assert float(response.headers["x-request-duration-ms"]) >= 0


def test_session_metrics_count_calls_by_route_template(client, new_session):
    sid = new_session["id"]
    client.get(f"/task-sessions/{sid}")
    client.get(f"/task-sessions/{sid}")
    client.post(f"/task-sessions/{sid}/steps/step_1/move", json={"state": "active"})

    totals = client.get(f"/task-sessions/{sid}/metrics").json()
    assert totals["task_session_id"] == sid

    by_name = {call["name"]: call for call in totals["calls"]}
    assert by_name["GET /task-sessions/{session_id}"]["count"] == 2
    assert (
        by_name["POST /task-sessions/{session_id}/steps/{step_id}/move"]["count"] == 1
    )
    assert all(call["kind"] == "api" for call in totals["calls"])
    assert totals["total_cost_usd"] == 0


def test_metrics_calls_and_health_checks_are_not_counted(client, new_session):
    sid = new_session["id"]
    client.get("/health")
    client.get(f"/task-sessions/{sid}/metrics")
    names = [
        c["name"] for c in client.get(f"/task-sessions/{sid}/metrics").json()["calls"]
    ]
    assert not any("metrics" in name or "health" in name for name in names)


def test_overall_metrics_cover_every_session(client, new_session):
    totals = client.get("/metrics").json()
    assert totals["task_session_id"] is None
    assert totals["total_calls"] >= 1


def test_metrics_for_unknown_session_is_404(client):
    assert client.get("/task-sessions/9999/metrics").status_code == 404
