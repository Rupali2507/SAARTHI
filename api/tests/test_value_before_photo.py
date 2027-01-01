def test_value_sent_before_the_photo_gets_a_reply_not_an_error(client):
    worker = client.get("/auth/me").json()
    client.post("/task-packs/load")
    session_id = client.post(
        "/task-sessions/",
        json={
            "worker_id": worker["id"],
            "pack_id": "EQUIPMENT_CHECK_001",
            "version": 2,
        },
    ).json()["id"]

    response = client.post(
        f"/task-sessions/{session_id}/messages", json={"text": "P 14", "lang": "en"}
    )

    assert response.status_code == 201
    body = response.json()
    assert "needs a photo" in body["copilot_message"]["text"]
    assert body["observations"][0]["value"] == "P 14"
    assert body["session"]["current_step_id"] == "step_1"
