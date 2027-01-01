"""A known session must always produce exactly this report."""


def test_report_for_a_known_session(client, new_session):
    base = f"/task-sessions/{new_session['id']}"
    client.put(f"{base}/fields/voltage", json={"value": 180, "source_type": "manual"})
    client.post(f"{base}/evidence", json={"content": "voltage 210 V"})
    client.post(f"{base}/extract")

    report = client.get(f"{base}/validation").json()

    assert report["summary"] == {"pass": 0, "fail": 1, "cannot_evaluate": 0}
    assert [(r["rule_id"], r["result"], r["value"]) for r in report["rules"]] == [
        ("voltage_range", "fail", "180")
    ]
    assert [(c["calculation_id"], c["result"]) for c in report["calculations"]] == [
        ("voltage_deviation", 50.0)
    ]
    assert [
        (c["field_id"], [side["value"] for side in c["sides"]])
        for c in report["contradictions"]
    ] == [("voltage", ["180", "210"])]
    assert [(m["kind"], m["id"]) for m in report["missing"]] == [
        ("field", "equipment_id"),
        ("field", "condition"),
    ]
