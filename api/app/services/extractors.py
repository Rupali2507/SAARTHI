"""Rule-based extractors. When in doubt they find nothing."""

import re
import unicodedata

from api.app.services.numbers import (
    UNITS,
    extract_numbers,
    extract_unit,
    format_number,
    same_unit,
)

MAX_WINDOW = 12  # spoken words that can make up one value


def names(field: dict, definition: dict) -> list[str]:
    """The words a source may use for this field."""
    found = {field["label"], field.get("label_hi"), field["id"].replace("_", " ")}
    for term in definition.get("terminology", []):
        words = list(term.get("translations", {}).values())
        if term.get("term") == field["id"] or field["label"] in words:
            found.update(words)
    return sorted({w.lower() for w in found if w}, key=len, reverse=True)


def find(field: dict, definition: dict, text: str) -> str | None:
    """The field's value in one line of text, or None."""
    lower = text.lower()
    named = next((n for n in names(field, definition) if n in lower), None)

    if field["type"] == "number":
        unit, said = field.get("unit"), extract_unit(text)
        if unit and said and not same_unit(said, unit):
            return None
        # A bare unit is enough only if no other field uses it.
        only_one = sum(f.get("unit") == unit for f in definition["fields"]) == 1
        if not (named or (unit and said and same_unit(said, unit) and only_one)):
            return None
        numbers = extract_numbers(text)
        return format_number(numbers[0]) if len(numbers) == 1 else None

    if not named:
        return None
    # Text needs a separator ("Equipment ID: PX-4081"), so prose is never guessed at.
    pattern = re.escape(named) + r"\s*(?:[:#=]|\s-\s|\bis\b)\s*(.+)"
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(1).strip(" .।") or None if match else None


def from_box(field: dict, definition: dict, text: str) -> str | None:
    """The value in a box the worker marked for this field, so no name is needed."""
    if field["type"] == "number":
        said = extract_unit(text)
        if field.get("unit") and said and not same_unit(said, field["unit"]):
            return None
        numbers = extract_numbers(text)
        return format_number(numbers[0]) if len(numbers) == 1 else None
    if value := find(field, definition, text):
        return value
    rest = text.strip()
    for name in names(field, definition):
        if rest.lower().startswith(name):
            rest = rest[len(name) :]
            break
    return rest.strip(" :#=-.।") or None


def _in_word(char: str) -> bool:
    return unicodedata.category(char)[0] in "LMN"  # M keeps Hindi vowel signs


def _splits(text: str, at: int) -> bool:
    """True if cutting here would break a word, a number or a code like PX-4081."""
    if at <= 0 or at >= len(text):
        return False
    before, after = text[at - 1], text[at]
    if _in_word(before) and _in_word(after):
        return True
    for joiner, left, right in (
        (after, before, text[at + 1 : at + 2]),
        (before, text[at - 2 : at - 1], after),
    ):
        if not (left and right):
            continue
        if joiner in "-/_" and _in_word(left) and _in_word(right):
            return True
        if joiner in ".," and left.isdigit() and right.isdigit():
            return True
    return False


def locate(part: str, whole: str, unit: str | None = None) -> int | None:
    """Where `part` stands on its own in `whole`, or None."""
    at = whole.find(part) if part.strip() else -1
    while at >= 0:
        end = at + len(part)
        suffix = re.match(r"[^\W\d_]+", whole[end:])  # the "V" of "230V"
        with_unit = bool(
            unit
            and suffix
            and part[-1].isdigit()
            and UNITS.get(suffix[0].lower(), suffix[0]) == unit
        )
        if not _splits(whole, at) and (with_unit or not _splits(whole, end)):
            return at
        at = whole.find(part, at + 1)
    return None


def supported(field: dict, value: str, quote: str, source: str) -> bool:
    """The anti-fabrication guard: the quote is in the source, the value in the quote."""
    unit = field.get("unit")
    if not value or locate(quote, source, unit) is None:
        return False
    if field["type"] == "number":
        said = extract_unit(quote)
        if unit and said and not same_unit(said, unit):
            return False
        # "230" must not be taken out of "2300"
        return value in [format_number(n) for n in extract_numbers(quote)]
    return locate(value, quote) is not None


def spoken_at(
    field: dict, value: str, text: str, words: list[dict], start: int, end: int
) -> dict:
    """The seconds in the recording where the value was said, from word timings."""
    placed, cursor, lower = [], 0, text.lower()
    for word in words:
        spoken = word["word"].strip().lower()
        at = lower.find(spoken, cursor) if spoken else -1
        if at >= 0:
            cursor = at + len(spoken)
            placed.append((at, cursor, word))
    inside = [p for p in placed if p[0] < end and p[1] > start]
    if not inside:
        return {}

    def says(window) -> bool:
        said = text[window[0][0] : window[-1][1]]
        if field["type"] == "number":
            return [format_number(n) for n in extract_numbers(said)] == [value]
        return value.lower() in said.lower()

    # The shortest run of words that says the value; else the whole quote.
    windows = (
        inside[i : i + size]
        for size in range(1, min(len(inside), MAX_WINDOW) + 1)
        for i in range(len(inside) - size + 1)
    )
    best = next((w for w in windows if says(w)), inside)
    return {"start_s": best[0][2]["start"], "end_s": best[-1][2]["end"]}
