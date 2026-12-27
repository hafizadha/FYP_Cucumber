from types import SimpleNamespace
from unittest.mock import Mock

from server.robot_sync import RobotSync


def make_sync():
    store = Mock()
    store.is_deleted.return_value = False
    store.image_kinds.return_value = {"roi"}
    settings = SimpleNamespace(robot_api_base_url="", request_timeout_s=1,
                               public_base_url="http://localhost:8000")
    return RobotSync(settings, store), store


def test_history_is_saved():
    sync, store = make_sync()
    sync._ingest({"id": "cuke_0001"})
    store.upsert_record.assert_called_once_with({"id": "cuke_0001"}, {})


def test_deleted_records_are_skipped():
    sync, store = make_sync()
    store.is_deleted.return_value = True
    sync._ingest({"id": "cuke_0001"})
    store.upsert_record.assert_not_called()


def test_live_state_proxies_frame_and_grade():
    sync, _ = make_sync()
    sync.client = Mock()
    sync.client.get_json.return_value = {
        "armStatus": "GRADING", "latestGradeId": "cuke_0001",
        "frame": {"url": "http://robot/media/live.jpg?v=42", "instanceIds": ["cucumber"]},
    }
    assert sync.live_state() == {
        "armStatus": "GRADING", "latestGradeId": "cuke_0001",
        "frame": {"url": "http://localhost:8000/media/live.jpg?v=42", "instanceIds": ["cucumber"]},
    }
    sync.client.get_json.assert_called_once_with("/health?include_records=false")


def test_stale_frame():
    sync, _ = make_sync()
    sync.client = Mock()
    sync.client.get_json.return_value = {"armStatus": "IDLE", "frame": None}
    assert sync.live_state() == {"armStatus": "IDLE", "frame": None, "latestGradeId": None}
