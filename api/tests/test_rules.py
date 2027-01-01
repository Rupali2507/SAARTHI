import pytest

from api.app.services.rules import evaluate

RANGE = {
    "id": "voltage_range",
    "field": "voltage",
    "operator": "between",
    "value": [200, 250],
    "message": "Voltage is outside the range",
}


def result_of(rule, value):
    return evaluate([rule], {rule["field"]: value})[0]["result"]


@pytest.mark.parametrize(
    "value, expected",
    [
        ("199.9", "fail"),
        ("200", "pass"),
        ("230", "pass"),
        ("250", "pass"),
        ("250.1", "fail"),
        ("abc", "cannot_evaluate"),
        ("nan", "cannot_evaluate"),
        (None, "cannot_evaluate"),
    ],
)
def test_between(value, expected):
    assert result_of(RANGE, value) == expected


@pytest.mark.parametrize(
    "operator, limit, value, expected",
    [
        ("less_than", 180, "179", "pass"),
        ("less_than", 180, "180", "fail"),
        ("greater_than", 10, "11", "pass"),
        ("at_most", 10, "10", "pass"),
        ("at_least", 10, "9", "fail"),
        ("equals", "Good", " good ", "pass"),
        ("one_of", ["Good", "Fair"], "Poor", "fail"),
        ("between", [200], "230", "cannot_evaluate"),
        ("something_new", 1, "1", "cannot_evaluate"),
    ],
)
def test_operators(operator, limit, value, expected):
    rule = {"id": "r", "field": "f", "operator": operator, "value": limit}
    assert result_of(rule, value) == expected


def test_message_only_on_a_failed_rule():
    assert evaluate([RANGE], {"voltage": "180"})[0]["message"] == RANGE["message"]
    assert evaluate([RANGE], {"voltage": "230"})[0]["message"] is None
