"""Scoring for the speech test: word error rate, wrong numbers accepted, good clips rejected.

Pure functions, so they are tested without any audio. scripts/eval_speech.py runs the real
recordings through them.
"""

import csv
from collections import defaultdict
from pathlib import Path

from api.app.services import numbers

REQUIRED_COLUMNS = {
    "file",
    "speaker",
    "condition",
    "said",
    "number",
    "unit",
    "held_out",
}


def canonical(text: str) -> list[str]:
    """Words to compare. Spoken numbers become digits and unit words become one spelling.

    "two hundred thirty volts" and "230 V" must count as the same thing, because the
    app only cares about the number it would save.
    """
    tokens = numbers._tokens(text)
    result, i = [], 0
    while i < len(tokens):
        read = numbers._whole(tokens, i)
        if read is None:
            token = tokens[i]
            result.append(numbers.UNITS.get(token, token).lower())
            i += 1
            continue
        value, i = read
        if i < len(tokens) and tokens[i] in numbers.POINT:
            digits, i = "", i + 1
            while i < len(tokens):
                part = numbers._value(tokens[i])
                if part is None or part != int(part) or part < 0:
                    break
                digits += tokens[i] if tokens[i].isdigit() else str(int(part))
                i += 1
            if digits:
                value += float(f"0.{digits}")
        result.append(numbers.format_number(value))
    return result


def word_errors(reference: list[str], heard: list[str]) -> int:
    """Fewest word changes (add, remove, swap) that turn the heard words into the reference."""
    row = list(range(len(heard) + 1))
    for i, ref_word in enumerate(reference, start=1):
        previous, row = row, [i]
        for j, heard_word in enumerate(heard, start=1):
            cost = 0 if ref_word == heard_word else 1
            row.append(min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + cost))
    return row[-1]


def number_outcome(text: str, number: float | None, unit: str | None) -> str | None:
    """What the app would do with this text: 'right', 'wrong' or 'none' (it would ask again).

    None means the clip has no number to check.
    """
    if number is None:
        return None
    found = numbers.extract_numbers(text)
    if len(found) != 1:
        return "none"
    heard_unit = numbers.extract_unit(text)
    if unit and heard_unit and heard_unit.lower() != unit.lower():
        return "wrong"
    return "right" if abs(found[0] - number) < 1e-6 else "wrong"


def read_labels(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"labels.csv is missing columns: {', '.join(sorted(missing))}"
            )
        rows = []
        for line in reader:
            number = (line["number"] or "").strip()
            rows.append(
                {
                    "file": line["file"].strip(),
                    "speaker": line["speaker"].strip(),
                    "condition": line["condition"].strip(),
                    "said": line["said"].strip(),
                    "number": float(number) if number else None,
                    "unit": (line["unit"] or "").strip() or None,
                    "held_out": line["held_out"].strip().lower()
                    in ("yes", "y", "true", "1"),
                }
            )
    return rows


def score_clip(
    row: dict, plain_text: str, terms_text: str, gate_reasons: list[str]
) -> dict:
    """One clip. plain_text and terms_text are what Whisper said without and with task terms.

    gate_reasons is why the noise gate would reject the clip (empty list = accepted).
    """
    reference = canonical(row["said"])
    plain_outcome = number_outcome(plain_text, row["number"], row["unit"])
    terms_outcome = number_outcome(terms_text, row["number"], row["unit"])
    rejected = bool(gate_reasons)
    return {
        "file": row["file"],
        "condition": row["condition"],
        "speaker": row["speaker"],
        "held_out": row["held_out"],
        "ref_words": len(reference),
        "plain_errors": word_errors(reference, canonical(plain_text)),
        "terms_errors": word_errors(reference, canonical(terms_text)),
        "plain_outcome": plain_outcome,
        "terms_outcome": terms_outcome,
        "rejected": rejected,
        "gate_reasons": gate_reasons,
        # With the gate: a rejected clip is never saved, so it cannot be wrong.
        "pipeline_wrong": (not rejected) and terms_outcome == "wrong",
        "plain_wrong": plain_outcome == "wrong",
        "good_rejected": rejected and terms_outcome == "right",
        "has_number": row["number"] is not None,
    }


def summarise(scores: list[dict]) -> dict:
    """Totals for one group of clips."""
    words = sum(s["ref_words"] for s in scores)
    numbered = [s for s in scores if s["has_number"]]
    return {
        "clips": len(scores),
        "wer_plain": round(sum(s["plain_errors"] for s in scores) / words, 3)
        if words
        else None,
        "wer_terms": round(sum(s["terms_errors"] for s in scores) / words, 3)
        if words
        else None,
        "numbered": len(numbered),
        "wrong_plain": sum(s["plain_wrong"] for s in numbered),
        "wrong_pipeline": sum(s["pipeline_wrong"] for s in numbered),
        "rejected": sum(s["rejected"] for s in scores),
        "good_rejected": sum(s["good_rejected"] for s in numbered),
    }


def report(scores: list[dict]) -> dict:
    """Totals overall, by condition, and tuning clips against held-out clips."""
    groups: dict[str, list[dict]] = {"all clips": scores}
    by_condition = defaultdict(list)
    for score in scores:
        by_condition[score["condition"]].append(score)
    for name, items in sorted(by_condition.items()):
        groups[f"condition: {name}"] = items
    groups["tuning clips"] = [s for s in scores if not s["held_out"]]
    groups["held-out clips"] = [s for s in scores if s["held_out"]]
    return {name: summarise(items) for name, items in groups.items() if items}


def as_markdown(result: dict, notes: list[str]) -> str:
    lines = [
        (
            "| Group | Clips | WER plain | WER with terms | Wrong numbers (plain Whisper) "
            "| Wrong numbers accepted (our pipeline) | Rejected by gate | Good clips rejected |"
        ),
        "|---|---|---|---|---|---|---|---|",
    ]    
    for name, row in result.items():
        wer_plain = "-" if row["wer_plain"] is None else f"{row['wer_plain']:.1%}"
        wer_terms = "-" if row["wer_terms"] is None else f"{row['wer_terms']:.1%}"
        lines.append(
            f"| {name} | {row['clips']} | {wer_plain} | {wer_terms} "
            f"| {row['wrong_plain']} / {row['numbered']} "
            f"| {row['wrong_pipeline']} / {row['numbered']} "
            f"| {row['rejected']} | {row['good_rejected']} / {row['numbered']} |"
        )
    return "\n".join(lines + [""] + [f"- {note}" for note in notes])
