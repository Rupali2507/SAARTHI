"""The product never calls work safe, compliant, approved, certified or passed."""

import json
import re
from pathlib import Path

from api.app.services import readiness, replies

ROOT = Path(__file__).resolve().parents[2]
# "safe-area" is a CSS name for phone screen edges, not a claim.
CLAIM = re.compile(
    r"\b(safe(?!-area)|compliant|approved|certified|passed inspection)\b", re.IGNORECASE
)


def texts():
    yield "replies", json.dumps(replies.TEXT)
    for label in (readiness.INCOMPLETE, readiness.OPEN_ISSUES, readiness.FOR_REVIEW):
        yield "readiness", label
    for pattern in ("web/src/**/*.ts*", "packs/*.json"):
        for path in ROOT.glob(pattern):
            yield str(path.relative_to(ROOT)), path.read_text(encoding="utf-8")


def test_no_prohibited_claims_in_anything_we_show():
    found = [(name, m.group()) for name, text in texts() for m in CLAIM.finditer(text)]

    assert found == []


def test_the_check_really_catches_a_claim():
    assert CLAIM.search("This wiring is safe.")
