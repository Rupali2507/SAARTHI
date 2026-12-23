from api.app.services.task_pack_loader import load_all_task_packs


def test_load_all_task_packs():
    task_packs = load_all_task_packs()

    assert len(task_packs) >= 2

    pack_ids = [pack.pack_id for pack in task_packs]

    assert "SERVICE_VISIT_001" in pack_ids
    assert "EQUIPMENT_CHECK_001" in pack_ids
