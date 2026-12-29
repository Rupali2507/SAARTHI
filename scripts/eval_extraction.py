"""Score extraction on your dry runs: the full pipeline against the model alone.

    python scripts/eval_extraction.py

Reads eval/dry_runs.json and writes docs/extraction_eval.md. Needs LLM_API_KEY.
It measures extraction from text only, not speech recognition or OCR.
"""

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlmodel import Session, SQLModel, create_engine, select

from api.app.models import CallMetric
from api.app.services import llm, text_extraction
from api.app.services.numbers import extract_numbers, format_number
from api.app.services.task_pack_loader import load_task_pack


def clean(field: dict, value: str) -> str:
    """So that "230 V" and "230", or "Good" and "good", count as the same answer."""
    if field["type"] == "number":
        numbers = extract_numbers(value)
        if len(numbers) == 1:
            return format_number(numbers[0])
    return value.strip(" .।").casefold()


def is_invented(field: dict, value: str, sources: list[str]) -> bool:
    """True if no source says it at all."""
    if field["type"] == "number":
        said = {format_number(n) for text in sources for n in extract_numbers(text)}
        return value not in said
    return not any(value in text.casefold() for text in sources)


def score(runs: list[tuple], fields: dict) -> tuple[dict, list[str]]:
    """runs: (run, predicted pairs). Returns counts per field type, and mistakes."""
    counts, mistakes = {}, []
    for run, predicted in runs:
        truth = {f: clean(fields[f], v) for f, v in run["truth"].items()}
        guesses = {(f, clean(fields[f], v)) for f, v in predicted if f in fields}
        for field_id, field in fields.items():
            row = counts.setdefault(
                field["type"], {"right": 0, "proposed": 0, "expected": 0, "invented": 0}
            )
            values = [v for f, v in guesses if f == field_id]
            wanted = truth.get(field_id)
            row["proposed"] += len(values)
            row["expected"] += wanted is not None
            row["right"] += wanted in values
            row["invented"] += sum(
                is_invented(field, v, run["sources"]) for v in values
            )
            for value in values:
                if value != wanted:
                    mistakes.append(f"{run['id']}: {field_id} wrong value {value!r}")
            if wanted is not None and wanted not in values:
                mistakes.append(f"{run['id']}: {field_id} missed {wanted!r}")
    return counts, mistakes


def table(name: str, counts: dict) -> list[str]:
    def percent(top, bottom):
        return f"{top / bottom:.0%}" if bottom else "n/a"

    lines = [
        f"## {name}",
        "",
        "| Field type | Precision | Recall | Invented values |",
        "|---|---|---|---|",
    ]
    for kind, c in counts.items():
        precision = percent(c["right"], c["proposed"])
        recall = percent(c["right"], c["expected"])
        lines.append(f"| {kind} | {precision} | {recall} | {c['invented']} |")
    return lines + [""]


def main() -> None:
    if not llm.is_enabled():
        sys.exit("Set LLM_API_KEY in .env first: the comparison needs the model.")
    data = json.loads((ROOT / "eval/dry_runs.json").read_text(encoding="utf-8"))
    definition = load_task_pack(ROOT / "packs" / data["pack"]).model_dump()
    fields = {f["id"]: f for f in definition["fields"]}

    engine = create_engine("sqlite://")  # only holds the call timings
    SQLModel.metadata.create_all(engine)
    full, alone = [], []
    with Session(engine) as db:
        for run in data["runs"]:
            found, proposals = text_extraction.find_values(
                run["sources"], definition, 0, db
            )
            full.append((run, [(f["field_id"], f["value"]) for f in found]))
            alone.append((run, [(p["field_id"], p["value"]) for p in proposals]))
        calls = db.exec(select(CallMetric)).all()
    failed = sum(call.status_code != 200 for call in calls)
    if failed:
        sys.exit(f"{failed} model call(s) failed, so the scores would be wrong. Retry.")

    report = [f"# Extraction evaluation ({date.today()}, {len(data['runs'])} runs)", ""]
    mistakes = []
    for name, runs in (("Full pipeline", full), ("LLM only", alone)):
        counts, wrong = score(runs, fields)
        report += table(name, counts)
        mistakes += [f"- {name}: {line}" for line in wrong]
    report += ["## Wrong or missed (copy into failure_log.md with the cause)", ""]
    report += mistakes or ["None."]
    target = ROOT / "docs/extraction_eval.md"
    target.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
