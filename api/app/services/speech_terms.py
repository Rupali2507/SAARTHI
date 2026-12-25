"""Words from the task pack, given to Whisper as a hint so it spells equipment words right.

Whisper accepts a short text "prompt". It then expects those words and spellings in the
audio. It is only a nudge: the number rules and the noise gate still decide what is saved.
Set STT_TERMS=off to switch it off (the error-rate test uses that for its baseline).
"""

import os

MAX_CHARS = 300  # Whisper only reads about the last 220 tokens of a prompt

# The spoken name of a unit, for the terms that carry one.
UNIT_WORDS = {
    "V": "volts",
    "bar": "bar",
    "psi": "psi",
    "kg": "kilo",
    "C": "degrees celsius",
}


def terms_enabled() -> bool:
    return os.getenv("STT_TERMS", "on").lower() != "off"


def terms_prompt(definition: dict) -> str | None:
    """A short list of the pack's own words, or None when the pack has none."""
    words: list[str] = []

    def add(word: str | None) -> None:
        word = (word or "").strip()
        if word and word.lower() not in {w.lower() for w in words}:
            words.append(word)

    for term in definition.get("terminology", []):
        for text in term.get("translations", {}).values():
            add(text)
        add(UNIT_WORDS.get(term.get("unit") or ""))

    for field in definition.get("fields", []):
        add(field.get("label"))
        add(field.get("label_hi"))
        add(UNIT_WORDS.get(field.get("unit") or ""))

    if not words:
        return None

    prompt = "Equipment words: "
    for word in words:
        if len(prompt) + len(word) + 2 > MAX_CHARS:
            break
        prompt += word + ", "
    return prompt.rstrip(", ") + "."
