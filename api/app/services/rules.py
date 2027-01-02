"""Check recorded values against the task pack's validation rules.

Plain Python only: no database and no model. The same input always gives the same result.
"""

import math
import re
from datetime import date

PASS = "pass"
FAIL = "fail"
CANNOT_EVALUATE = "cannot_evaluate"  # no value yet, or a rule we cannot read


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _text(value) -> str:
    return str(value).strip().casefold()


def _compare(operator: str, value, limit) -> bool | None:
    """True or False, or None when the comparison cannot be made."""
    if operator == "equals":
        return None if limit is None else _text(value) == _text(limit)
    if operator == "one_of":
        if not isinstance(limit, list):
            return None
        return _text(value) in [_text(item) for item in limit]

    number = _number(value)
    if number is None:
        return None
    if operator == "between":
        if not isinstance(limit, list) or len(limit) != 2:
            return None
        low, high = _number(limit[0]), _number(limit[1])
        if low is None or high is None:
            return None
        return low <= number <= high

    bound = _number(limit)
    if bound is None:
        return None
    if operator == "less_than":
        return number < bound
    if operator == "greater_than":
        return number > bound
    if operator == "at_most":
        return number <= bound
    if operator == "at_least":
        return number >= bound
    return None  # an operator we do not know


def _date(value) -> date | None:
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        return None


def _check(rule: dict, values: dict, photographed: set) -> bool | None:
    operator, field_id = rule.get("operator"), rule.get("field")
    value = values.get(field_id)
    if operator == "required":
        return value is not None
    if operator == "requires_photo":
        return field_id in photographed
    if value is None:
        return None
    if operator in ("cross_field", "date_order"):  # this field <= the other one
        read = _date if operator == "date_order" else _number
        first, second = read(value), read(values.get(rule.get("other")))
        return None if first is None or second is None else first <= second
    if operator == "regex":
        pattern = rule.get("value")
        if not isinstance(pattern, str) or len(pattern) > 100:
            return None
        try:
            return re.fullmatch(pattern, str(value).strip()[:200]) is not None
        except re.error:
            return None
    return _compare(operator, value, rule.get("value"))


WORDING = {
    "required": "{field} must be recorded",
    "requires_photo": "{field} needs a photo",
    "equals": "{field} must be {value}",
    "one_of": "{field} must be one of: {value}",
    "between": "{field} must be between {value}",
    "less_than": "{field} must be less than {value}",
    "greater_than": "{field} must be more than {value}",
    "at_most": "{field} must be at most {value}",
    "at_least": "{field} must be at least {value}",
    "regex": "{field} must match the pattern {value}",
    "cross_field": "{field} must not be more than {other}",
    "date_order": "{field} must not be after {other}",
}


def describe(rule: dict, fields: dict) -> str:
    """The rule in plain words, for the results panel."""

    def name(key):
        field = fields.get(key)
        return field.label if field else key

    operator, value = rule.get("operator"), rule.get("value")
    if isinstance(value, list):
        joiner = " and " if operator == "between" else ", "
        value = joiner.join(str(item) for item in value)
    field = fields.get(rule.get("field"))
    unit = getattr(field, "unit", None)
    if unit and operator not in ("regex", "one_of"):
        value = f"{value} {unit}"
    wording = WORDING.get(operator, "{field}: rule " + str(operator))
    return wording.format(
        field=name(rule.get("field")), value=value, other=name(rule.get("other"))
    )


def evaluate(
    rules: list[dict], values: dict, photographed: set | None = None
) -> list[dict]:
    """One result per rule. `values` maps field id to the current value."""
    results = []
    for rule in rules:
        value = values.get(rule.get("field"))
        met = _check(rule, values, photographed or set())
        result = CANNOT_EVALUATE if met is None else PASS if met else FAIL
        results.append(
            {
                "rule_id": rule.get("id"),
                "field_id": rule.get("field"),
                "description": rule.get("description") or rule.get("message"),
                "result": result,
                "value": value,
                "expected": {
                    "operator": rule.get("operator"),
                    "value": rule.get("value"),
                },
                "message": rule.get("message") if result == FAIL else None,
            }
        )
    return results
