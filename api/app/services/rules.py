"""Check recorded values against the task pack's validation rules.

Plain Python only: no database and no model. The same input always gives the same result.
"""

import math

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


def evaluate(rules: list[dict], values: dict) -> list[dict]:
    """One result per rule. `values` maps field id to the current value."""
    results = []
    for rule in rules:
        value = values.get(rule.get("field"))
        met = None
        if value is not None:
            met = _compare(rule.get("operator"), value, rule.get("value"))
        result = CANNOT_EVALUATE if met is None else PASS if met else FAIL
        results.append(
            {
                "rule_id": rule.get("id"),
                "field_id": rule.get("field"),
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
