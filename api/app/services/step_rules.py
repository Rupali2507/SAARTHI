"""Rules for moving a checklist step from one state to another.

Plain Python only: no database and no FastAPI, so it is easy to test.
"""

from dataclasses import dataclass, field
from enum import Enum


class StepState(str, Enum):
    pending = "pending"
    active = "active"
    captured = "captured"
    needs_attention = "needs_attention"
    escalated = "escalated"
    skipped_with_reason = "skipped_with_reason"


@dataclass
class StepInfo:
    """The few things about a step that the rules need."""

    id: str
    mandatory: bool
    after: list[str] = field(default_factory=list)  # steps that must be done first


class MoveError(Exception):
    """A refused move. The API layer turns this into an HTTP error."""

    def __init__(
        self, status_code: int, code: str, message: str, details: dict | None = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


# A step counts as "done" (so later steps can unlock) when it is captured or skipped.
DONE_STATES = {StepState.captured, StepState.skipped_with_reason}

# From each state, the states a step may move to. Everything else is refused.
ALLOWED_MOVES = {
    StepState.pending: {StepState.active},
    StepState.active: {
        StepState.captured,
        StepState.needs_attention,
        StepState.skipped_with_reason,
        StepState.escalated,
    },
    StepState.captured: {StepState.active, StepState.needs_attention},
    StepState.needs_attention: {
        StepState.active,
        StepState.skipped_with_reason,
        StepState.escalated,
    },
    StepState.escalated: {StepState.active, StepState.captured},
    StepState.skipped_with_reason: {StepState.active},
}


def find_step(steps: list[StepInfo], step_id: str) -> StepInfo:
    return next(step for step in steps if step.id == step_id)


def blocking_steps(
    steps: list[StepInfo], step_id: str, states: dict[str, StepState]
) -> list[str]:
    """Steps in this step's `after` list that are not done yet."""
    step = find_step(steps, step_id)
    return [other for other in step.after if states[other] not in DONE_STATES]


def check_move(
    steps: list[StepInfo],
    step_id: str,
    new_state: StepState,
    reason: str | None,
    states: dict[str, StepState],
) -> None:
    """Raise MoveError if the move is not allowed. Does nothing when it is fine.

    `states` maps every step id of the session to its current state.
    """
    step = find_step(steps, step_id)
    current = states[step_id]

    # 1. Is this move in the table at all?
    if new_state not in ALLOWED_MOVES[current]:
        allowed = sorted(state.value for state in ALLOWED_MOVES[current])
        raise MoveError(
            409,
            "illegal_transition",
            f"Cannot move step {step_id} from {current.value} to {new_state.value}.",
            {"from": current.value, "to": new_state.value, "allowed": allowed},
        )

    # 2. Starting a step: earlier steps must be done, and no other step may be active.
    if new_state == StepState.active:
        blockers = blocking_steps(steps, step_id, states)
        if blockers:
            raise MoveError(
                409,
                "step_locked",
                f"Step {step_id} is locked until {', '.join(blockers)} are done.",
                {"locked_by": blockers},
            )
        for other_id, other_state in states.items():
            if other_id != step_id and other_state == StepState.active:
                raise MoveError(
                    409,
                    "another_step_active",
                    f"Finish step {other_id} before starting step {step_id}.",
                    {"active_step_id": other_id},
                )

    # 3. Skipping: only optional steps, and only with a reason.
    if new_state == StepState.skipped_with_reason:
        if step.mandatory:
            raise MoveError(
                409,
                "mandatory_step_cannot_skip",
                f"Step {step_id} is mandatory and cannot be skipped.",
            )
        if not reason or len(reason.strip()) < 3:
            raise MoveError(
                422,
                "reason_required",
                "Please give a reason for skipping (at least 3 characters).",
            )


def current_step_id(steps: list[StepInfo], states: dict[str, StepState]) -> str | None:
    """The step the worker should be on now.

    That is the active step, or else the first mandatory step (in checklist order)
    that is still pending and not locked. None when there is nothing left to start.
    """
    for step in steps:
        if states[step.id] == StepState.active:
            return step.id

    for step in steps:
        if (
            step.mandatory
            and states[step.id] == StepState.pending
            and not blocking_steps(steps, step.id, states)
        ):
            return step.id

    return None


def count_progress(
    steps: list[StepInfo], states: dict[str, StepState]
) -> dict[str, int]:
    """How far along the checklist is."""
    captured = sum(1 for step in steps if states[step.id] == StepState.captured)
    mandatory_pending = sum(
        1 for step in steps if step.mandatory and states[step.id] != StepState.captured
    )
    return {
        "captured": captured,
        "total": len(steps),
        "mandatory_pending": mandatory_pending,
    }
