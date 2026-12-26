"""Values in plain text: rules first, then the model, then the guard. Saves nothing.

The app and scripts/eval_extraction.py both use this, so the score is for the real code.
"""

from sqlmodel import Session

from api.app.services import extractors, llm_extractor


def find_values(
    texts: list[str], definition: dict, session_id: int, db: Session
) -> tuple[list[dict], list[dict]]:
    """(supported findings, everything the model proposed before the guard)."""
    fields = {f["id"]: f for f in definition.get("fields", [])}
    found, by_rule = [], set()
    for index, text in enumerate(texts):
        for field_id, field in fields.items():
            value = extractors.find(field, definition, text)
            if value and extractors.supported(field, value, text, text):
                found.append(_finding(index, field_id, value, text, "rule"))
                by_rule.add((index, field_id))

    proposals = llm_extractor.propose(texts, list(fields.values()), session_id, db)
    for item in proposals:
        index, field = item["source"], fields.get(item["field_id"])
        if not field or (index, field["id"]) in by_rule:
            continue
        value, quote = item["value"].strip(), item["quote"]
        # An unsupported proposal is dropped, never repaired.
        if extractors.supported(field, value, quote, texts[index]):
            found.append(_finding(index, field["id"], value, quote, "llm"))
    return found, proposals


def _finding(index, field_id, value, quote, extractor) -> dict:
    return {
        "index": index,
        "field_id": field_id,
        "value": value,
        "quote": quote,
        "extractor": extractor,
    }
