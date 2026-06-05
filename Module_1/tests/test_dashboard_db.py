import sqlite3
import pytest

from dashboard_db import init_db, insert_inference, recent_inferences


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


def _record(**overrides):
    base = {
        "ts": "2026-05-19T10:00:00",
        "source_filename": "cuke.jpg",
        "thumbnail_path": "thumb.png",
        "confidence": 0.94,
        "grade": "A",
        "flags": "",
        "curvature_ratio": 0.01,
        "curvature_cat": "STRAIGHT",
        "color_unreliable_pct": 2.1,
        "color_grade": "A",
        "defects_rots_pct": 0.0,
        "defects_scars_pct": 0.0,
        "defects_cat": "NONE",
    }
    base.update(overrides)
    return base


def test_init_db_creates_inferences_table(tmp_db):
    init_db(tmp_db)
    with sqlite3.connect(tmp_db) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='inferences'"
        ).fetchall()
    assert rows == [("inferences",)]


def test_init_db_is_idempotent(tmp_db):
    init_db(tmp_db)
    init_db(tmp_db)


def test_insert_inference_returns_row_id(tmp_db):
    init_db(tmp_db)
    rid = insert_inference(_record(), path=tmp_db)
    assert rid == 1
    rid2 = insert_inference(_record(), path=tmp_db)
    assert rid2 == 2


def test_recent_inferences_returns_newest_first(tmp_db):
    init_db(tmp_db)
    insert_inference(_record(ts="2026-05-19T10:00:00"), path=tmp_db)
    insert_inference(_record(ts="2026-05-19T12:00:00"), path=tmp_db)
    insert_inference(_record(ts="2026-05-19T11:00:00"), path=tmp_db)
    rows = recent_inferences(path=tmp_db)
    assert [r["ts"] for r in rows] == [
        "2026-05-19T12:00:00",
        "2026-05-19T11:00:00",
        "2026-05-19T10:00:00",
    ]


def test_recent_inferences_respects_limit(tmp_db):
    init_db(tmp_db)
    for i in range(5):
        insert_inference(_record(ts=f"2026-05-19T10:0{i}:00"), path=tmp_db)
    rows = recent_inferences(limit=2, path=tmp_db)
    assert len(rows) == 2
