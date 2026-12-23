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


def test_valid_task_pack_with_assets_and_terminology():
    valid_data = {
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
                "file_path": "assets/equipment.jpg",
                "step_id": "step_1",
            },
            {
                "id": "asset_2",
                "type": "document",
                "file_path": "assets/manual.pdf",
            },
        ],
        "terminology": [
            {
                "term": "voltage",
                "translations": {
                    "en": "Voltage",
                    "hi": "वोल्टेज",
                    "hinglish": "Bijli ka voltage",
                },
                "unit": "V",
            }
        ],
    }

    task_pack = TaskPackSchema.model_validate(valid_data)

    assert task_pack.pack_id == "TEST_PACK"
    assert len(task_pack.supplied_assets) == 2
    assert len(task_pack.terminology) == 1
    assert task_pack.terminology[0].translations["hi"] == "वोल्टेज"
