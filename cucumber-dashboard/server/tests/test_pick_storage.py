"""Check predicted grasp coordinates in the dashboard database."""
import sqlite3
from contextlib import closing

from server.db import RecordStore


def test_predicted_grasp_storage(tmp_path):
    path = tmp_path / "cucumber.db"
    store = RecordStore(path)
    grade = dict(id="valid", timestamp="2026-12-29T00:00:00Z", grade="A",
                 confidence=0.91, flags=[],
                 pick=dict(x=0.42, y=-0.03, z=0.0, angleRad=0.5))
    store.add_record(grade, {})
    store.add_record(dict(grade, id="missing", flags=["no_grasp"],
                          pick=dict(x=0, y=0, z=0, angleRad=0)), {})
    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute(
            "SELECT id, pick_x, pick_y, pick_z, pick_angle_rad FROM records ORDER BY id"
        ).fetchall()
    assert rows == [
        ("missing", None, None, None, None),
        ("valid", 0.42, -0.03, 0.0, 0.5),
    ]
