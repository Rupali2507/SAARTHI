import json
from pathlib import Path

from pydantic import ValidationError

from api.app.schemas.task_pack import TaskPackSchema


PACKS_DIR = Path(__file__).resolve().parents[3] / "packs"


def load_task_pack(file_path: Path) -> TaskPackSchema:
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in {file_path.name}: {error}"
        ) from error

    try:
        return TaskPackSchema.model_validate(data)

    except ValidationError as error:
        raise ValueError(
            f"Invalid task pack in {file_path.name}:\n{error}"
        ) from error


def load_all_task_packs() -> list[TaskPackSchema]:
    if not PACKS_DIR.exists():
        raise FileNotFoundError(
            f"Task packs directory not found: {PACKS_DIR}"
        )

    pack_files = sorted(PACKS_DIR.glob("*.json"))

    if not pack_files:
        raise ValueError("No task pack JSON files found")

    task_packs = []

    for file_path in pack_files:
        task_pack = load_task_pack(file_path)
        task_packs.append(task_pack)

    return task_packs