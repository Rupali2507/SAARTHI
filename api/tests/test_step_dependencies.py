import pytest
from pydantic import ValidationError

from api.app.schemas.task_pack import TaskPackSchema


def make_pack(steps):
    return {
        "pack_id": "TEST_PACK",
        "version": 1,
        "title": "Test pack",
        "steps": steps,
        "fields": [],
    }


def step(step_id, after=None, mandatory=True):
    data = {"id": step_id, "instruction": f"Do {step_id}", "mandatory": mandatory}
    if after is not None:
        data["after"] = after
    return data


def test_steps_are_mandatory_with_no_dependencies_by_default():
    pack = TaskPackSchema.model_validate(
        make_pack([{"id": "a", "instruction": "Do a"}])
    )

    assert pack.steps[0].mandatory is True
    assert pack.steps[0].after == []


def test_valid_dependencies_are_accepted():
    pack = TaskPackSchema.model_validate(
        make_pack([step("a"), step("b", ["a"]), step("c", ["a", "b"])])
    )

    assert pack.steps[2].after == ["a", "b"]


def test_optional_step_is_accepted():
    pack = TaskPackSchema.model_validate(
        make_pack([step("a"), step("b", mandatory=False)])
    )

    assert pack.steps[1].mandatory is False


def test_duplicate_step_ids_are_rejected():
    with pytest.raises(ValidationError, match="Step ids must be unique"):
        TaskPackSchema.model_validate(make_pack([step("a"), step("a")]))


def test_unknown_after_step_is_rejected():
    with pytest.raises(ValidationError, match="unknown step 'zzz'"):
        TaskPackSchema.model_validate(make_pack([step("a", ["zzz"])]))


def test_step_cannot_come_after_itself():
    with pytest.raises(ValidationError, match="in a circle"):
        TaskPackSchema.model_validate(make_pack([step("a", ["a"])]))


def test_circular_dependency_is_rejected():
    steps = [step("a", ["c"]), step("b", ["a"]), step("c", ["b"]), step("d")]

    with pytest.raises(ValidationError, match="in a circle: a, b, c"):
        TaskPackSchema.model_validate(make_pack(steps))
