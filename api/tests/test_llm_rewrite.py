import pytest

from api.app.services.llm import CHATTER


@pytest.mark.parametrize(
    "answer, chatter",
    [
        ("Write any extra notes.", False),
        ("Look at the machine.", False),
        ("I need the original checklist instruction to rewrite it.", True),
        ("Could you share it?", True),
        ("Sure.", True),
    ],
)
def test_chatter_is_recognised(answer, chatter):
    assert bool(CHATTER.search(answer)) is chatter
