import pytest

from api.app.services.step_rules import (
    ALLOWED_MOVES,
    MoveError,
    StepInfo,
    StepState,
    blocking_steps,
    check_move,
)

S = StepState

STEPS = [
    StepInfo("a", mandatory=True),
    StepInfo("b", mandatory=True, after=["a"]),
    StepInfo("c", mandatory=True, after=["a", "b"]),
    StepInfo("d", mandatory=False, after=["c"]),
    StepInfo("e", mandatory=False),
]


def all_pending():
    return {step.id: S.pending for step in STEPS}


def refused(step_id, new_state, states, reason=None):
    with pytest.raises(MoveError) as caught:
        check_move(STEPS, step_id, new_state, reason, states)
    return caught.value


def test_the_move_table():
    assert ALLOWED_MOVES == {
        S.pending: {S.active},
        S.active: {S.captured, S.needs_attention, S.skipped_with_reason, S.escalated},
        S.captured: {S.active, S.needs_attention},
        S.needs_attention: {S.active, S.skipped_with_reason, S.escalated},
        S.escalated: {S.active, S.captured},
        S.skipped_with_reason: {S.active},
    }


ILLEGAL_PAIRS = [(a, b) for a in S for b in S if b not in ALLOWED_MOVES[a]]


@pytest.mark.parametrize(("current", "new"), ILLEGAL_PAIRS)
def test_every_illegal_move_is_refused(current, new):
    states = all_pending()
    states["a"] = current
    error = refused("a", new, states)
    assert error.code == "illegal_transition" and error.status_code == 409
    assert error.details["from"] == current.value and error.details["to"] == new.value


def test_pending_cannot_jump_to_captured():
    assert refused("a", S.captured, all_pending()).details["allowed"] == ["active"]


def test_first_step_can_start():
    check_move(STEPS, "a", S.active, None, all_pending())


def test_locked_step_cannot_start():
    error = refused("b", S.active, all_pending())
    assert error.code == "step_locked" and error.details == {"locked_by": ["a"]}


def test_step_unlocks_after_the_earlier_step_is_captured():
    states = all_pending()
    states["a"] = S.captured
    check_move(STEPS, "b", S.active, None, states)


def test_two_dependencies_are_both_listed():
    states = all_pending()
    assert blocking_steps(STEPS, "c", states) == ["a", "b"]
    states["a"] = S.captured
    assert blocking_steps(STEPS, "c", states) == ["b"]


def test_a_skipped_step_counts_as_done():
    states = all_pending()
    states["a"], states["b"] = S.captured, S.skipped_with_reason
    assert blocking_steps(STEPS, "c", states) == []


def test_only_one_step_can_be_active():
    states = all_pending()
    states["a"] = S.active
    error = refused("e", S.active, states)
    assert error.code == "another_step_active" and error.details == {
        "active_step_id": "a"
    }


def test_a_captured_step_can_be_reopened():
    states = all_pending()
    states["a"] = S.captured
    check_move(STEPS, "a", S.active, None, states)


def test_escalated_step_can_be_captured_after_review():
    states = all_pending()
    states["a"] = S.escalated
    check_move(STEPS, "a", S.captured, None, states)


def test_mandatory_step_cannot_be_skipped():
    states = all_pending()
    states["a"] = S.active
    error = refused("a", S.skipped_with_reason, states, reason="no time today")
    assert error.code == "mandatory_step_cannot_skip" and error.status_code == 409


@pytest.mark.parametrize("reason", [None, "", "  ", "ab"])
def test_skipping_needs_a_real_reason(reason):
    states = all_pending()
    states["e"] = S.active
    error = refused("e", S.skipped_with_reason, states, reason=reason)
    assert error.code == "reason_required" and error.status_code == 422


def test_optional_step_can_be_skipped_with_a_reason():
    states = all_pending()
    states["e"] = S.active
    check_move(STEPS, "e", S.skipped_with_reason, "customer was not there", states)
