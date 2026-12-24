def test_web_app_origin_is_allowed(client):
    response = client.options(
        "/workers/",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_unknown_origin_is_not_allowed(client):
    response = client.options(
        "/workers/",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_reviewer_can_list_all_sessions_and_filter_by_status(client, new_session):
    sid = new_session["id"]
    everything = client.get("/task-sessions/").json()
    assert [s["id"] for s in everything] == [sid]

    assert client.get("/task-sessions/?status=submitted").json() == []
    assert len(client.get("/task-sessions/?status=created").json()) == 1
