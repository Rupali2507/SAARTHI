"""Topics a task pack puts out of scope. A match only decides who answers."""

import re

QUESTION = re.compile(
    r"\?|\b(how|why|what|should|can|could|shall|kya|kaise|kyu|kyun|kyon)\b"
    r"|क्या|कैसे|क्यों"
)


def topic_for(text: str, definition: dict) -> dict | None:
    """The pack topic a question is about. Statements never match."""
    cleaned = text.strip().lower()
    if not QUESTION.search(cleaned):  # "I replaced the fuse" is an observation
        return None
    for topic in definition.get("out_of_scope_topics", []):
        for word in topic["keywords"]:
            # Must start a word, so "fix" does not match "prefix".
            if re.search(rf"(?<![a-z]){re.escape(word.lower())}", cleaned):
                return topic
    return None
