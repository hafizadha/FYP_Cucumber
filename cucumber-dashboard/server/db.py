from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    grade TEXT NOT NULL,
    confidence REAL NOT NULL,
    flags TEXT NOT NULL,
    curvature_ratio REAL NOT NULL,
    curvature_category TEXT NOT NULL,
    curvature_spine_length_px REAL NOT NULL,
    curvature_straightness REAL NOT NULL,
    colour_grade TEXT NOT NULL,
    colour_green_pct REAL NOT NULL,
    colour_yellow_pct REAL NOT NULL,
    colour_glare_pct REAL NOT NULL,
    defect_category TEXT NOT NULL,
    defect_rot_pct REAL NOT NULL,
    defect_scar_pct REAL NOT NULL,
    pick_x REAL,
    pick_y REAL,
    pick_z REAL,
    pick_angle_rad REAL,
    arm_status TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_records_timestamp
    ON records (timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_records_grade
    ON records (grade);

CREATE TABLE IF NOT EXISTS record_images (
    record_id TEXT NOT NULL REFERENCES records (id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    data BLOB NOT NULL,
    PRIMARY KEY (record_id, kind)
);

CREATE TABLE IF NOT EXISTS counters (
    name TEXT PRIMARY KEY,
    value INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS deleted_records (
    id TEXT PRIMARY KEY,
    deleted_at TEXT NOT NULL
);
"""


class RecordStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def next_record_id(self, prefix: str = "cuke", name: str = "record") -> str:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO counters (name, value) VALUES (?, 1)
                ON CONFLICT (name) DO UPDATE SET value = value + 1
                """,
                (name,),
            )
            value = conn.execute(
                "SELECT value FROM counters WHERE name = ?", (name,)
            ).fetchone()[0]
        return f"{prefix}_{int(value):04d}"

    def add_record(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]],
    ) -> None:
        self._write_record(record, images, replace_images=True)

    def upsert_record(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]] | None = None,
    ) -> None:
        self._write_record(record, images or {}, replace_images=False)

    def _write_record(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]],
        replace_images: bool,
    ) -> None:
        curvature = record.get("curvature") or {}
        colour = record.get("colour") or {}
        defects = record.get("defects") or {}
        pick = record.get("pick") or {}
        # ROS sends zero placeholders when no base-frame grasp is available.
        has_pick = bool(pick) and "no_grasp" not in (record.get("flags") or [])

        values = (
            str(record["id"]),
            str(record["timestamp"]),
            str(record["grade"]),
            float(record["confidence"]),
            json.dumps(record.get("flags") or []),
            float(curvature.get("ratio", 0.0)),
            str(curvature.get("category", "UNKNOWN")),
            float(curvature.get("spineLengthPx", 0.0)),
            float(curvature.get("straightness", 0.0)),
            str(colour.get("grade", "UNKNOWN")),
            float(colour.get("greenPct", 0.0)),
            float(colour.get("yellowPct", 0.0)),
            float(colour.get("glarePct", 0.0)),
            str(defects.get("category", "UNKNOWN")),
            float(defects.get("rotPct", 0.0)),
            float(defects.get("scarPct", 0.0)),
            float(pick["x"]) if has_pick else None,
            float(pick["y"]) if has_pick else None,
            float(pick["z"]) if has_pick else None,
            float(pick["angleRad"]) if has_pick else None,
            record.get("armStatus"),
            datetime.now(timezone.utc).isoformat(),
        )

        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO records (
                    id, timestamp, grade, confidence, flags,
                    curvature_ratio, curvature_category,
                    curvature_spine_length_px, curvature_straightness,
                    colour_grade, colour_green_pct, colour_yellow_pct,
                    colour_glare_pct,
                    defect_category, defect_rot_pct, defect_scar_pct,
                    pick_x, pick_y, pick_z, pick_angle_rad,
                    arm_status, created_at
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?
                )
                ON CONFLICT (id) DO UPDATE SET
                    timestamp = excluded.timestamp,
                    grade = excluded.grade,
                    confidence = excluded.confidence,
                    flags = excluded.flags,
                    curvature_ratio = excluded.curvature_ratio,
                    curvature_category = excluded.curvature_category,
                    curvature_spine_length_px = excluded.curvature_spine_length_px,
                    curvature_straightness = excluded.curvature_straightness,
                    colour_grade = excluded.colour_grade,
                    colour_green_pct = excluded.colour_green_pct,
                    colour_yellow_pct = excluded.colour_yellow_pct,
                    colour_glare_pct = excluded.colour_glare_pct,
                    defect_category = excluded.defect_category,
                    defect_rot_pct = excluded.defect_rot_pct,
                    defect_scar_pct = excluded.defect_scar_pct,
                    pick_x = excluded.pick_x,
                    pick_y = excluded.pick_y,
                    pick_z = excluded.pick_z,
                    pick_angle_rad = excluded.pick_angle_rad,
                    arm_status = excluded.arm_status,
                    created_at = excluded.created_at
                """,
                values,
            )
            if replace_images:
                conn.execute(
                    "DELETE FROM record_images WHERE record_id = ?", (record["id"],)
                )
            if images:
                conn.executemany(
                    """
                    INSERT INTO record_images (record_id, kind, mime_type, data)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (record_id, kind) DO UPDATE SET
                        mime_type = excluded.mime_type,
                        data = excluded.data
                    """,
                    [
                        (
                            record["id"],
                            kind,
                            mime_type,
                            sqlite3.Binary(data),
                        )
                        for kind, (data, mime_type) in images.items()
                    ],
                )

    def all_record_ids(self) -> list[str]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT id FROM records ORDER BY timestamp DESC"
            ).fetchall()
        return [str(row["id"]) for row in rows]

    def delete_images(
        self, record_id: str, kinds: list[str] | None = None
    ) -> None:
        with closing(self._connect()) as conn, conn:
            if kinds is None:
                conn.execute(
                    "DELETE FROM record_images WHERE record_id = ?",
                    (record_id,),
                )
                return
            conn.executemany(
                "DELETE FROM record_images WHERE record_id = ? AND kind = ?",
                [(record_id, kind) for kind in kinds],
            )

    def replace_images(
        self, record_id: str, images: Mapping[str, tuple[bytes, str]]
    ) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "DELETE FROM record_images WHERE record_id = ?", (record_id,)
            )
            if images:
                conn.executemany(
                    """
                    INSERT INTO record_images (record_id, kind, mime_type, data)
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (
                            record_id,
                            kind,
                            mime_type,
                            sqlite3.Binary(data),
                        )
                        for kind, (data, mime_type) in images.items()
                    ],
                )

    def record_exists(self, record_id: str) -> bool:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT 1 FROM records WHERE id = ?", (record_id,)
            ).fetchone()
        return row is not None

    def delete_record(self, record_id: str) -> bool:
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
            if cursor.rowcount == 0:
                return False
            conn.execute(
                """
                INSERT INTO deleted_records (id, deleted_at) VALUES (?, ?)
                ON CONFLICT (id) DO UPDATE SET deleted_at = excluded.deleted_at
                """,
                (record_id, datetime.now(timezone.utc).isoformat()),
            )
        return True

    def is_deleted(self, record_id: str) -> bool:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT 1 FROM deleted_records WHERE id = ?", (record_id,)
            ).fetchone()
        return row is not None

    def image_kinds(self, record_id: str) -> set[str]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT kind FROM record_images WHERE record_id = ?", (record_id,)
            ).fetchall()
        return {str(row["kind"]) for row in rows}

    def list_records(self, limit: int, media_base: str) -> list[dict]:
        with closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT r.*, GROUP_CONCAT(i.kind) AS image_kinds
                FROM records AS r
                LEFT JOIN record_images AS i ON i.record_id = r.id
                GROUP BY r.id
                ORDER BY r.timestamp DESC
                LIMIT ?
                """,
                (max(1, int(limit)),),
            ).fetchall()
        return [self._row_to_record(row, media_base) for row in rows]

    def latest_record(self, media_base: str) -> dict | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT r.*, GROUP_CONCAT(i.kind) AS image_kinds
                FROM records AS r
                LEFT JOIN record_images AS i ON i.record_id = r.id
                GROUP BY r.id
                ORDER BY r.timestamp DESC
                LIMIT 1
                """
            ).fetchone()
        return self._row_to_record(row, media_base) if row is not None else None

    def get_record(self, record_id: str, media_base: str) -> dict | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT r.*, GROUP_CONCAT(i.kind) AS image_kinds
                FROM records AS r
                LEFT JOIN record_images AS i ON i.record_id = r.id
                WHERE r.id = ?
                GROUP BY r.id
                """,
                (record_id,),
            ).fetchone()
        return self._row_to_record(row, media_base) if row is not None else None

    def get_image(self, record_id: str, kind: str) -> tuple[bytes, str] | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                """
                SELECT mime_type, data FROM record_images
                WHERE record_id = ? AND kind = ?
                """,
                (record_id, kind),
            ).fetchone()
        if row is None:
            return None
        return bytes(row["data"]), str(row["mime_type"])

    def count(self) -> int:
        with closing(self._connect()) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0])

    def _row_to_record(self, row: sqlite3.Row, media_base: str) -> dict:
        record = {
            "id": row["id"],
            "timestamp": row["timestamp"],
            "grade": row["grade"],
            "confidence": row["confidence"],
            "flags": json.loads(row["flags"] or "[]"),
            "curvature": {
                "ratio": row["curvature_ratio"],
                "category": row["curvature_category"],
                "spineLengthPx": row["curvature_spine_length_px"],
                "straightness": row["curvature_straightness"],
            },
            "colour": {
                "grade": row["colour_grade"],
                "greenPct": row["colour_green_pct"],
                "yellowPct": row["colour_yellow_pct"],
                "glarePct": row["colour_glare_pct"],
            },
            "defects": {
                "category": row["defect_category"],
                "rotPct": row["defect_rot_pct"],
                "scarPct": row["defect_scar_pct"],
            },
            "images": {},
        }

        kinds = str(row["image_kinds"] or "")
        for kind in (k for k in kinds.split(",") if k):
            record["images"][kind] = (
                f"{media_base}/media/records/{record['id']}/{kind}"
            )

        if row["pick_x"] is not None:
            record["pick"] = {
                "x": row["pick_x"],
                "y": row["pick_y"],
                "z": row["pick_z"],
                "angleRad": row["pick_angle_rad"],
            }
        if row["arm_status"]:
            record["armStatus"] = row["arm_status"]

        return record
