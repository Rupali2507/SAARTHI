"""Run the task pack's formulas.

The formula is parsed, never executed with eval: only numbers, the named inputs,
+ - * /, abs, min and max are understood.
"""

import ast
import math
import operator
from datetime import date

MAX_FORMULA_LENGTH = 200

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
FUNCTIONS = {"abs": abs, "min": min, "max": max}


def _value(node: ast.AST, names: dict[str, float]) -> float:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in names:
        return names[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_value(node.operand, names)
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left, right = _value(node.left, names), _value(node.right, names)
        return OPERATORS[type(node.op)](left, right)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in FUNCTIONS
        and not node.keywords
    ):
        return FUNCTIONS[node.func.id](*[_value(arg, names) for arg in node.args])
    raise ValueError("This formula uses something that is not allowed")


def compute(formula: str, names: dict[str, float]) -> float | None:
    """The result, or None when the formula cannot be worked out."""
    if not isinstance(formula, str) or len(formula) > MAX_FORMULA_LENGTH:
        return None
    try:
        result = _value(ast.parse(formula, mode="eval").body, names)
    except (SyntaxError, ValueError, TypeError, ArithmeticError):
        return None
    return result if math.isfinite(result) else None


# unit -> (kind, size in the base unit)
UNITS = {
    "v": ("volt", 1),
    "mv": ("volt", 0.001),
    "kv": ("volt", 1000),
    "bar": ("pressure", 1),
    "kpa": ("pressure", 0.01),
    "psi": ("pressure", 0.0689476),
    "m": ("length", 1),
    "cm": ("length", 0.01),
    "mm": ("length", 0.001),
    "kg": ("mass", 1),
    "g": ("mass", 0.001),
    "s": ("time", 1),
    "min": ("time", 60),
    "h": ("time", 3600),
}


def convert(number: float, source: str | None, target: str | None) -> float:
    """ValueError when the two units cannot be converted."""
    if not target or source == target:
        return number
    first, second = UNITS.get((source or "").lower()), UNITS.get(target.lower())
    if not first or not second or first[0] != second[0]:
        raise ValueError("These units cannot be converted")
    return number * first[1] / second[1]


def _input(value, field: dict, unit: str | None) -> float:
    if field.get("type") == "date":  # dates become day numbers, so spans subtract
        return float(date.fromisoformat(str(value)).toordinal())
    return convert(float(value), field.get("unit"), unit)


def run(
    calculations: list[dict], values: dict, fields: dict | None = None
) -> list[dict]:
    """One result per calculation. `values` maps field id to the current value."""
    results = []
    for item in calculations:
        inputs = item.get("inputs", {})
        used = {name: values.get(field_id) for name, field_id in inputs.items()}
        try:
            names = {
                name: _input(
                    value,
                    (fields or {}).get(inputs[name], {}),
                    item.get("input_units", {}).get(name),
                )
                for name, value in used.items()
            }
        except (TypeError, ValueError):  # a value is missing or is not a number
            names = None
        result = None if names is None else compute(item.get("formula"), names)
        if result is not None and item.get("round") is not None:
            result = round(result, item["round"])
        results.append(
            {
                "calculation_id": item.get("id"),
                "label": item.get("label"),
                "formula": item.get("formula"),
                "inputs": [
                    {"name": name, "field_id": field_id, "value": used[name]}
                    for name, field_id in inputs.items()
                ],
                "result": result,
                "unit": item.get("output_unit"),
            }
        )
    return results
