import pytest

from api.app.services import speech_eval as ev


def test_spoken_and_written_numbers_compare_equal():
    assert (
        ev.canonical("Two hundred thirty volts")
        == ev.canonical("230 V")
        == ["230", "v"]
    )
    assert ev.canonical("pressure paanch bar hai") == ["pressure", "5", "bar", "hai"]
    assert ev.canonical("two point five bar") == ev.canonical("2.5 bar")


def test_word_errors():
    assert ev.word_errors(["a", "b", "c"], ["a", "b", "c"]) == 0
    assert ev.word_errors(["a", "b", "c"], ["a", "x", "c"]) == 1  # one swap
    assert ev.word_errors(["a", "b", "c"], ["a"]) == 2  # two missing
    assert ev.word_errors([], ["a", "b"]) == 2  # two extra


@pytest.mark.parametrize(
    "text, expected",
    [
        ("two hundred thirty volts", "right"),
        ("pressure 230 volts", "right"),
        ("two hundred forty volts", "wrong"),
        ("230 bar", "wrong"),  # right number, wrong unit
        ("it is 230 or 240", "none"),  # two numbers: the app would ask again
        ("two thirty volts", "none"),  # also two numbers: it asks, it never guesses
        ("no idea", "none"),
    ],
)
def test_number_outcome(text, expected):
    assert ev.number_outcome(text, 230, "V") == expected


def test_a_clip_without_a_number_is_not_number_scored():
    assert ev.number_outcome("anything", None, None) is None


def row(
    said="two hundred thirty volts",
    number=230.0,
    unit="V",
    held_out=False,
    condition="quiet",
):
    return {
        "file": "c.wav",
        "speaker": "a",
        "condition": condition,
        "said": said,
        "number": number,
        "unit": unit,
        "held_out": held_out,
    }


def test_the_gate_turns_a_wrong_number_into_a_rejection():
    wrong = ev.score_clip(
        row(), "two hundred forty volts", "two hundred forty volts", []
    )
    assert wrong["pipeline_wrong"] and wrong["plain_wrong"]

    gated = ev.score_clip(
        row(), "two hundred forty volts", "two hundred forty volts", ["too_noisy"]
    )
    assert not gated["pipeline_wrong"] and gated["plain_wrong"]


def test_a_rejected_clip_that_would_have_been_right_counts_as_a_good_clip_lost():
    lost = ev.score_clip(row(), "230 volts", "230 volts", ["too_quiet"])
    assert lost["good_rejected"]
    kept = ev.score_clip(row(), "230 volts", "230 volts", [])
    assert not kept["good_rejected"]


def test_report_splits_conditions_and_held_out_clips():
    scores = [
        ev.score_clip(row(condition="quiet"), "230 volts", "230 volts", []),
        ev.score_clip(
            row(condition="noisy", held_out=True),
            "two hundred forty volts",
            "230 volts",
            [],
        ),
    ]
    result = ev.report(scores)
    assert result["all clips"]["clips"] == 2
    assert result["condition: noisy"]["wrong_plain"] == 1
    assert result["condition: noisy"]["wrong_pipeline"] == 0
    assert result["held-out clips"]["clips"] == 1
    assert "WER" in ev.as_markdown(result, ["note"])


def test_labels_are_read_and_checked(tmp_path):
    good = tmp_path / "labels.csv"
    good.write_text(
        "file,speaker,condition,said,number,unit,held_out\n"
        "c01.m4a,rupali,quiet,two hundred thirty volts,230,V,no\n"
        "c02.m4a,friend1,noisy,pressure paanch bar hai,5,bar,yes\n"
        "c03.m4a,friend1,quiet,all fine,,,yes\n",
        encoding="utf-8",
    )
    rows = ev.read_labels(good)
    assert [r["held_out"] for r in rows] == [False, True, True]
    assert rows[2]["number"] is None

    bad = tmp_path / "bad.csv"
    bad.write_text("file,said\nc.m4a,hi\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing columns"):
        ev.read_labels(bad)
