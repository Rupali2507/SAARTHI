def upload_tasklist(
    client, session_id, content, filename="my-checklist.txt", mime="text/plain"
):
    return client.post(
        f"/task-sessions/{session_id}/tasklist",
        files={"file": (filename, content, mime)},
    )


def test_uploaded_checklist_replaces_the_untouched_starter(client, new_session):
    response = upload_tasklist(
        client,
        new_session["id"],
        b"1. Check the lockout\n2. Take a photo of the pressure gauge\n3. Record the reading",
    )

    assert response.status_code == 200, response.text
    detail = response.json()
    assert [step["instruction"] for step in detail["steps"]] == [
        "Check the lockout",
        "Take a photo of the pressure gauge",
        "Record the reading",
    ]
    assert detail["steps"][0]["locked"] is False
    assert detail["steps"][1]["locked"] is True
    assert detail["steps"][1]["required_evidence_types"] == ["photo"]
    assert detail["progress"] == {"captured": 0, "total": 3, "mandatory_pending": 3}

    timeline = client.get(f"/task-sessions/{new_session['id']}/timeline").json()
    assert any(item["event_type"] == "tasklist_uploaded" for item in timeline)
    assert client.get(f"/task-sessions/{new_session['id']}/audit/verify").json()[
        "valid"
    ]


def test_an_empty_tasklist_is_rejected_without_replacing_the_starter(
    client, new_session
):
    response = upload_tasklist(client, new_session["id"], b"\n  \n")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "empty_tasklist"
    detail = client.get(f"/task-sessions/{new_session['id']}").json()
    assert detail["steps"]
    assert detail["steps"][0]["instruction"] != "Check the lockout"


def test_upload_after_work_starts_creates_a_fresh_session(client, new_session):
    session_id = new_session["id"]
    started = client.post(
        f"/task-sessions/{session_id}/steps/step_1/move",
        json={"state": "active"},
    )
    assert started.status_code == 200

    response = upload_tasklist(client, session_id, b"1. New checklist step")

    assert response.status_code == 200, response.text
    new_task = response.json()
    assert new_task["id"] != session_id
    assert new_task["status"] == "created"
    assert [step["instruction"] for step in new_task["steps"]] == ["New checklist step"]
    original = client.get(f"/task-sessions/{session_id}").json()
    assert original["status"] == "in_progress"
    assert original["steps"][0]["state"] == "active"


def test_tasklist_upload_rejects_unsupported_files(client, new_session):
    response = upload_tasklist(
        client,
        new_session["id"],
        b"not a spreadsheet",
        "checklist.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_media_type"
