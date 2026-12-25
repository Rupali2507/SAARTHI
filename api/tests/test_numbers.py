import pytest

from api.app.services.numbers import extract_numbers, extract_unit


@pytest.mark.parametrize(
    "text, numbers",
    [
        ("230", [230]),
        ("it shows 231.5 volts", [231.5]),
        ("1,200", [1200]),
        ("pressure paanch bar", [5]),
        ("do point paanch", [2.5]),
        ("two and a half", [2.5]),
        ("ढाई किलो", [2.5]),
        ("saadhe teen", [3.5]),
        ("paune do bar", [1.75]),
        ("bees", [20]),
        ("do sau tees volt", [230]),
        ("दो सौ इकतीस", [231]),
        ("two hundred and thirty one", [231]),
        ("sau sattais", [127]),
        ("minus five degrees", [-5]),
        ("२३०", [230]),
        ("230 or 240", [230, 240]),
        ("two three zero", [2, 3, 0]),
        ("how do I read this", []),
        ("five point", []),
        ("no reading", []),
    ],
)
def test_extract_numbers(text, numbers):
    assert extract_numbers(text) == numbers


def test_extract_unit():
    assert extract_unit("paanch bar hai") == "bar"
    assert extract_unit("do sau tees वोल्ट") == "V"
    assert extract_unit("230") is None


def test_temperature_uses_the_pack_spelling():
    assert extract_unit("thirty degrees") == "C"
    assert extract_unit("tees डिग्री") == "C"
