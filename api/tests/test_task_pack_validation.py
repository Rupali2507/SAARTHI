import pytest
from pydantic import ValidationError

from api.app.schemas.task_pack import TaskPackSchema


def test_invalid_task_pack():
    invalid_data = {
        "pack_id": "INVALID_PACK",
        "version": 1,
        "title": "Invalid Task"
    }

    with pytest.raises(ValidationError):
        TaskPackSchema.model_validate(invalid_data)