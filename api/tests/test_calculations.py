import pytest

from api.app.services.calculations import compute, run


@pytest.mark.parametrize(
    "formula, expected",
    [
        ("a + b * 2", 13),
        ("(a + b) / 2", 4),
        ("abs(b - a)", 2),
        ("max(a, b) - min(a, b)", 2),
        ("-a", -3),
    ],
)
def test_allowed_formulas(formula, expected):
    assert compute(formula, {"a": 3, "b": 5}) == expected


@pytest.mark.parametrize(
    "formula",
    [
        "a / 0",
        "unknown + 1",
        "a ** 100",
        "a.real",
        "__import__('os')",
        "open('x')",
        "a +",
        "",
        "a" * 300,
    ],
)
def test_refused_formulas(formula):
    assert compute(formula, {"a": 3}) is None


DEVIATION = {
    "id": "voltage_deviation",
    "label": "Difference from 230 V",
    "inputs": {"v": "voltage"},
    "formula": "abs(v - 230)",
    "output_unit": "V",
    "round": 1,
}


def test_result_keeps_its_inputs():
    result = run([DEVIATION], {"voltage": "218.46"})[0]

    assert result["result"] == 11.5
    assert result["inputs"] == [{"name": "v", "field_id": "voltage", "value": "218.46"}]


def test_missing_input_gives_no_result():
    assert run([DEVIATION], {})[0]["result"] is None
