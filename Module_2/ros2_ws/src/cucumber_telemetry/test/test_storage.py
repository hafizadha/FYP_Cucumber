"""Unit tests for the SQLite record/image store."""
import json

from cucumber_telemetry.records import build_record
from cucumber_telemetry.storage import RecordStore


def make_record(record_id: str, grade: str = "A", with_pick: bool = True) -> dict:
    return build_record(
        record_id=record_id,
        timestamp="2026-01-01T00:00:00+00:00",
        grade=grade,
        confidence=0.93,
        flags=["low_confidence"],
        curvature={
            "ratio": 0.02,
            "category": "STRAIGHT",
            "spine_length_px": 500.0,
        },
        colour={
            "grade": "A",
            "green_pct": 98.0,
            "yellow_pct": 2.0,
            "glare_pct": 1.0,
        },
        defects={"category": "NONE", "rot_pct": 0.0, "scar_pct": 0.5},
        pick=(
            {"x": 0.3, "y": 0.1, "z": 0.08, "angle_rad": 0.2}
            if with_pick
            else None
        ),
        arm_status="GRADING",
    )


def test_record_round_trip_with_image_blobs(tmp_path):
    store = RecordStore(tmp_path / "records.db")
    record = make_record("cuke_0001")
    png = b"\x89PNG\r\n\x1a\nfake"
    jpg = b"\xff\xd8\xff\xe0fake"
    store.add_record(
        record,
        {
            "roi": (png, "image/png"),
            "annotated": (jpg, "image/jpeg"),
        },
    )

    loaded = store.get_record("cuke_0001", "http://robot:8000")
    assert loaded is not None
    assert loaded["id"] == "cuke_0001"
    assert loaded["grade"] == "A"
    assert loaded["curvature"]["straightness"] == 0.98
    assert loaded["colour"]["yellowPct"] == 2.0
    assert loaded["pick"]["angleRad"] == 0.2
    assert loaded["images"]["roi"] == (
        "http://robot:8000/media/records/cuke_0001/roi"
    )
    json.dumps(loaded, allow_nan=False)

    assert store.get_image("cuke_0001", "roi") == (png, "image/png")
    assert store.get_image("cuke_0001", "annotated") == (jpg, "image/jpeg")
    assert store.get_image("cuke_0001", "missing") is None


def test_records_are_ordered_limited_and_counted(tmp_path):
    store = RecordStore(tmp_path / "records.db")
    for i in range(1, 4):
        record = make_record(f"cuke_{i:04d}", grade="ABC"[i - 1])
        record["timestamp"] = f"2026-01-0{i}T00:00:00+00:00"
        store.add_record(record, {})

    assert store.count() == 3
    newest = store.list_records(2, "http://robot:8000")
    assert [r["id"] for r in newest] == ["cuke_0003", "cuke_0002"]
    assert store.latest_record("http://robot:8000")["id"] == "cuke_0003"
    assert store.get_record("missing", "http://robot:8000") is None


def test_ids_continue_after_reopening_database(tmp_path):
    path = tmp_path / "records.db"
    first = RecordStore(path)
    assert first.next_record_id("cuke") == "cuke_0001"
    assert first.next_record_id("cuke") == "cuke_0002"

    second = RecordStore(path)
    assert second.next_record_id("cuke") == "cuke_0003"


def test_record_update_replaces_images(tmp_path):
    store = RecordStore(tmp_path / "records.db")
    record = make_record("cuke_0001")
    store.add_record(record, {"roi": (b"old", "image/png")})
    store.add_record(record, {"annotated": (b"new", "image/jpeg")})

    loaded = store.get_record("cuke_0001", "http://robot:8000")
    assert list(loaded["images"]) == ["annotated"]
    assert store.get_image("cuke_0001", "roi") is None
