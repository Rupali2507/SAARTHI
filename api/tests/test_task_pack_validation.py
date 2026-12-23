import pytest
from pydantic import ValidationError

from api.app.schemas.task_pack import TaskPackSchema


def test_invalid_task_pack():
    invalid_data = {"pack_id": "INVALID_PACK", "version": 1, "title": "Invalid Task"}

    with pytest.raises(ValidationError):
        TaskPackSchema.model_validate(invalid_data)


def test_asset_with_invalid_step_id():
    invalid_data = {
        "pack_id": "TEST_PACK",
        "version": 1,
        "title": "Test Pack",
        "steps": [
            {
                "id": "step_1",
                "instruction": "Inspect equipment",
            }
        ],
        "fields": [],
        "supplied_assets": [
            {
                "id": "asset_1",
                "type": "photo",
                "file_path": "assets/photo.jpg",
                "step_id": "step_99",
            }
        ],
    }

    with pytest.raises(ValidationError):
        TaskPackSchema.model_validate(invalid_data)
