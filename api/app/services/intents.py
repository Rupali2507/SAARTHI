"""Work out what the worker means. Plain rules; no database, no LLM."""

import re

ASK_CONCLUSION = (
    r"\b(is|are) (it|this|that|these|the) (\w+ )?(safe|ok|okay|fine|compliant)\b"
    r"|\bcan i (use|start|tell|switch)\b|\bshould i\b"
    r"|\b(safe|theek|thik) hai\s*(kya|\?)|\bkya .*(safe|theek|thik) hai\b"
    r"|सुरक्षित है"
    r"|\bcan i (run|operate|turn)\b|\bis (everything|all) (\w+ )?(safe|ok|okay|fine|alright)\b"
    r"|\b(safe|ok|okay|fine) (right|na)\W*$"
    r"|\bkya (main|mai|hum) .*(sakta|sakti|sakte) (hu|hun|hoon|hain|hai)\b"
    r"|\bchala (du|doon|dun)\b"
    r"|\bchalu kar (sakta|sakti|sakte|du|doon|dun)\b"
    r"|(चालू|इस्तेमाल) कर (सकता|सकती|सकते|दूँ|दूं)"
    r"|\b(safe|theek|thik) hai na\b"
)
WHAT_IS_NEEDED = (
    r"\bwhat (is needed|do you need|should be done)\b"
    r"|\bkya (chahiye|karna hai)\b|क्या चाहिए|क्या करना है"
)
CORRECTION = (
    r"\b(that|it) (was|is) wrong\b|\bwrong value\b|^\s*correction\b"
    r"|\bgalat (tha|value|bola)\b|गलत था|गलत बोला"
)
# Checked in this order: the first match wins. A request for a judgment comes first,
# so it can never be saved as an observation.
RULES: list[tuple[str, str]] = [
    ("ask_conclusion", ASK_CONCLUSION),
    ("correction", CORRECTION),
    ("repeat", r"\b(repeat|say (that )?again|phir se|dobara)\b|दोबारा|फिर से"),
    ("what_is_needed", WHAT_IS_NEEDED),
    ("dont_know", r"\b(i )?(don'?t|do not) know\b|\bpata nahi\b|पता नहीं"),
    ("skip", r"^\s*(please )?skip\b|\bchhod do\b|छोड़ दो"),
    ("go_next", r"^\s*(next( step)?|aage|agla|आगे|अगला)\W*$"),
    ("go_back", r"\bgo back\b|^\s*(back|previous)\b|\bpichla\b|पीछे|पिछला"),
]


def detect_intent(text: str) -> dict:
    """Return {label, confidence, method}."""
    cleaned = text.strip().lower()
    for label, pattern in RULES:
        if re.search(pattern, cleaned):
            return {"label": label, "confidence": 0.9, "method": "rule"}

    # Nothing matched. A statement is probably an observation; a question is not.
    if not cleaned or cleaned.endswith("?"):
        return {"label": "other", "confidence": 0.3, "method": "rule"}
    return {"label": "provide_observation", "confidence": 0.6, "method": "rule"}
