"""
SQLite persistence for the dashboard.

One table, `inferences`, holding one row per dashboard inference.
Schema mirrors CSV_FIELDS from inference.py (minus cuke_idx, which is
always 0 for the single-cucumber dashboard).
"""

import sqlite3
from pathlib import Path

DB_PATH = Path("cucumber_history.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS inferences (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts                      TEXT    NOT NULL,
    source_filename         TEXT    NOT NULL,
    thumbnail_path          TEXT    NOT NULL,
    confidence              REAL    NOT NULL,
    grade                   TEXT    NOT NULL,
    flags                   TEXT,
    curvature_ratio         REAL,
    curvature_cat           TEXT,
    color_unreliable_pct    REAL,
    color_grade             TEXT,
    defects_rots_pct        REAL,
    defects_scars_pct       REAL,
    defects_cat             TEXT
);
CREATE INDEX IF NOT EXISTS idx_inferences_ts ON inferences(ts DESC);
"""

_INSERT_FIELDS = [
    "ts", "source_filename", "thumbnail_path", "confidence",
    "grade", "flags", "curvature_ratio", "curvature_cat",
    "color_unreliable_pct", "color_grade",
    "defects_rots_pct", "defects_scars_pct", "defects_cat",
]


def init_db(path: Path = DB_PATH) -> None:
    """Create the inferences table if missing. Idempotent."""
    with sqlite3.connect(path) as conn:
        conn.executescript(_SCHEMA)


def insert_inference(record: dict, path: Path = DB_PATH) -> int:
    """Insert one record and return the new row id."""
    cols = ", ".join(_INSERT_FIELDS)
    placeholders = ", ".join("?" * len(_INSERT_FIELDS))
    values = [record.get(k) for k in _INSERT_FIELDS]
    sql = f"INSERT INTO inferences ({cols}) VALUES ({placeholders})"
    with sqlite3.connect(path) as conn:
        cur = conn.execute(sql, values)
        return cur.lastrowid


def recent_inferences(limit: int = 50, path: Path = DB_PATH) -> list[dict]:
    """Return up to `limit` most recent rows as dicts, newest first."""
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM inferences ORDER BY ts DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
