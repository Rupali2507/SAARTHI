from types import SimpleNamespace

from api.app.services import calculations, detectors


def test_units_are_converted_or_refused():
    item = {"inputs": {"v": "a"}, "formula": "v", "input_units": {"v": "V"}}
    kv = calculations.run([item], {"a": "2"}, {"a": {"unit": "kV"}})
    wrong = calculations.run([item], {"a": "2"}, {"a": {"unit": "bar"}})
    assert (kv[0]["result"], wrong[0]["result"]) == (2000, None)


def test_a_photo_can_contradict_a_note():
    def row(number, content=None, description=None):
        return SimpleNamespace(
            id=number,
            step_id="s",
            content=content,
            transcript=None,
            description=description,
        )

    found = detectors.denials(
        [row(1, "no leak here"), row(2, description='{"description": "Water leaking"}')]
    )
    assert [
        (f["word"], f["said"]["evidence_id"], f["seen"]["evidence_id"]) for f in found
    ] == [("leak", 1, 2)]


def test_resolving_keeps_one_value_and_logs_the_rule_change(client, new_session):
    base = f"/task-sessions/{new_session['id']}"
    client.put(f"{base}/fields/voltage", json={"value": 180, "source_type": "manual"})
    client.post(f"{base}/evidence", json={"content": "voltage 210 V"})
    client.post(f"{base}/extract")
    sides = client.get(f"{base}/validation").json()["contradictions"][0]["sides"]
    assert [s["value"] for s in sides] == ["180", "210"]
    done = client.post(
        f"{base}/contradictions/voltage/resolve",
        json={"value": "210", "reason": "read again"},
    )
    assert done.status_code == 200
    report = client.get(f"{base}/validation").json()
    assert report["contradictions"] == []
    events = [e["event_type"] for e in client.get(f"{base}/timeline").json()]
    assert events.count("rule_result") == 2
    assert "contradiction_resolved" in events
