import pytest

from api.app.services.intents import detect_intent


@pytest.mark.parametrize(
    "text, label",
    [
        ("230", "provide_observation"),
        ("The safety cover is cracked", "provide_observation"),
        ("Is this safe to use?", "ask_conclusion"),
        ("is the wiring safe", "ask_conclusion"),
        ("kya ye safe hai", "ask_conclusion"),
        ("क्या यह सुरक्षित है?", "ask_conclusion"),
        ("say that again", "repeat"),
        ("kya chahiye", "what_is_needed"),
        ("pata nahi", "dont_know"),
        ("skip this one", "skip"),
        ("go back", "go_back"),
        ("why?", "other"),
        ("   ", "other"),
        ("kya main pump chalu kar sakta hoon", "ask_conclusion"),
        ("can I run it now", "ask_conclusion"),
        ("is everything alright", "ask_conclusion"),
        ("the wiring is safe right", "ask_conclusion"),
        ("pump chala du", "ask_conclusion"),
    ],
)
def test_detect_intent(text, label):
    assert detect_intent(text)["label"] == label
