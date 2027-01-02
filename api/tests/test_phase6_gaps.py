from types import SimpleNamespace

from api.app.services import detectors, rules


def result(rule: dict, values: dict, photographed: set | None = None) -> str:
    return rules.evaluate([rule | {"field": "a"}], values, photographed)[0]["result"]


def test_new_rule_types():
    assert result({"operator": "required"}, {}) == "fail"
    assert result({"operator": "requires_photo"}, {}, {"a"}) == "pass"
    assert result({"operator": "regex", "value": "PX-[0-9]+"}, {"a": "PX-1"}) == "pass"
    order = {"operator": "date_order", "other": "b"}
    assert result(order, {"a": "2027-01-02", "b": "2027-01-01"}) == "fail"
    cross = {"operator": "cross_field", "other": "b"}
    assert result(cross, {"a": "5"}) == "cannot_evaluate"


def test_a_rejected_photo_stays_visible_after_a_retake():
    def photo(number: int, passed: str):
        quality = f'{{"passed": {passed}, "message": "Too blurry"}}'
        return SimpleNamespace(
            id=number, step_id="s", capture_method="camera", quality=quality, ocr=None
        )

    found = detectors.unreadable([photo(1, "false"), photo(2, "true")], {"s": ["a"]})
    assert [(f["evidence_id"], f["retaken"]) for f in found] == [(1, True)]
