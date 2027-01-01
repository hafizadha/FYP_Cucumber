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
        with closing(self._connect()) as connection, connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=5.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def nextRecordId(self, prefix: str = "cuke", name: str = "record") -> str:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO counters (name, value) VALUES (?, 1)
                ON CONFLICT (name) DO UPDATE SET value = value + 1
                """,
                (name,),
            )
            value = connection.execute(
                "SELECT value FROM counters WHERE name = ?", (name,)
            ).fetchone()[0]
        return f"{prefix}_{int(value):04d}"

    def addRecord(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]],
    ) -> None:
        self._writeRecord(record, images, replaceImages=True)

    def upsertRecord(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]] | None = None,
    ) -> None:
        self._writeRecord(record, images or {}, replaceImages=False)

    def _writeRecord(
        self,
        record: dict,
        images: Mapping[str, tuple[bytes, str]],
        replaceImages: bool,
    ) -> None:
        curvature = record.get("curvature") or {}
        colour = record.get("colour") or {}
        defects = record.get("defects") or {}
        pickTarget = record.get("pick") or {}
        # ROS sends zero placeholders when no base-frame grasp is available.
        hasPick = bool(pickTarget) and "no_grasp" not in (record.get("flags") or [])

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
            float(pickTarget["x"]) if hasPick else None,
            float(pickTarget["y"]) if hasPick else None,
            float(pickTarget["z"]) if hasPick else None,
            float(pickTarget["angleRad"]) if hasPick else None,
            record.get("armStatus"),
            datetime.now(timezone.utc).isoformat(),
        )

        with closing(self._connect()) as connection, connection:
            connection.execute(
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
            if replaceImages:
                connection.execute(
                    "DELETE FROM record_images WHERE record_id = ?", (record["id"],)
                )
            if images:
                connection.executemany(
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
                            imageKind,
                            mimeType,
                            sqlite3.Binary(imageBytes),
                        )
                        for imageKind, (imageBytes, mimeType) in images.items()
                    ],
                )

    def allRecordIds(self) -> list[str]:
        with closing(self._connect()) as connection:
            recordRows = connection.execute(
                "SELECT id FROM records ORDER BY timestamp DESC"
            ).fetchall()
        return [str(recordRow["id"]) for recordRow in recordRows]

    def deleteImages(
        self, recordId: str, kinds: list[str] | None = None
    ) -> None:
        with closing(self._connect()) as connection, connection:
            if kinds is None:
                connection.execute(
                    "DELETE FROM record_images WHERE record_id = ?",
                    (recordId,),
                )
                return
            connection.executemany(
                "DELETE FROM record_images WHERE record_id = ? AND kind = ?",
                [(recordId, imageKind) for imageKind in kinds],
            )

    def replaceImages(
        self, recordId: str, images: Mapping[str, tuple[bytes, str]]
    ) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "DELETE FROM record_images WHERE record_id = ?", (recordId,)
            )
            if images:
                connection.executemany(
                    """
                    INSERT INTO record_images (record_id, kind, mime_type, data)
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (
                            recordId,
                            imageKind,
                            mimeType,
                            sqlite3.Binary(imageBytes),
                        )
                        for imageKind, (imageBytes, mimeType) in images.items()
                    ],
                )

    def recordExists(self, recordId: str) -> bool:
        with closing(self._connect()) as connection:
            recordRow = connection.execute(
                "SELECT 1 FROM records WHERE id = ?", (recordId,)
            ).fetchone()
        return recordRow is not None

    def deleteRecord(self, recordId: str) -> bool:
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute("DELETE FROM records WHERE id = ?", (recordId,))
            if cursor.rowcount == 0:
                return False
            connection.execute(
                """
                INSERT INTO deleted_records (id, deleted_at) VALUES (?, ?)
                ON CONFLICT (id) DO UPDATE SET deleted_at = excluded.deleted_at
                """,
                (recordId, datetime.now(timezone.utc).isoformat()),
            )
        return True

    def isDeleted(self, recordId: str) -> bool:
        with closing(self._connect()) as connection:
            recordRow = connection.execute(
                "SELECT 1 FROM deleted_records WHERE id = ?", (recordId,)
            ).fetchone()
        return recordRow is not None

    def imageKinds(self, recordId: str) -> set[str]:
        with closing(self._connect()) as connection:
            recordRows = connection.execute(
                "SELECT kind FROM record_images WHERE record_id = ?", (recordId,)
            ).fetchall()
        return {str(recordRow["kind"]) for recordRow in recordRows}

    def listRecords(self, limit: int, mediaBase: str) -> list[dict]:
        with closing(self._connect()) as connection:
            recordRows = connection.execute(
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
        return [self._rowToRecord(recordRow, mediaBase) for recordRow in recordRows]

    def getRecord(self, recordId: str, mediaBase: str) -> dict | None:
        with closing(self._connect()) as connection:
            recordRow = connection.execute(
                """
                SELECT r.*, GROUP_CONCAT(i.kind) AS image_kinds
                FROM records AS r
                LEFT JOIN record_images AS i ON i.record_id = r.id
                WHERE r.id = ?
                GROUP BY r.id
                """,
                (recordId,),
            ).fetchone()
        return self._rowToRecord(recordRow, mediaBase) if recordRow is not None else None

    def getImage(self, recordId: str, imageKind: str) -> tuple[bytes, str] | None:
        with closing(self._connect()) as connection:
            recordRow = connection.execute(
                """
                SELECT mime_type, data FROM record_images
                WHERE record_id = ? AND kind = ?
                """,
                (recordId, imageKind),
            ).fetchone()
        if recordRow is None:
            return None
        return bytes(recordRow["data"]), str(recordRow["mime_type"])

    def count(self) -> int:
        with closing(self._connect()) as connection:
            return int(connection.execute("SELECT COUNT(*) FROM records").fetchone()[0])

    def _rowToRecord(self, recordRow: sqlite3.Row, mediaBase: str) -> dict:
        record = {
            "id": recordRow["id"],
            "timestamp": recordRow["timestamp"],
            "grade": recordRow["grade"],
            "confidence": recordRow["confidence"],
            "flags": json.loads(recordRow["flags"] or "[]"),
            "curvature": {
                "ratio": recordRow["curvature_ratio"],
                "category": recordRow["curvature_category"],
                "spineLengthPx": recordRow["curvature_spine_length_px"],
                "straightness": recordRow["curvature_straightness"],
            },
            "colour": {
                "grade": recordRow["colour_grade"],
                "greenPct": recordRow["colour_green_pct"],
                "yellowPct": recordRow["colour_yellow_pct"],
                "glarePct": recordRow["colour_glare_pct"],
            },
            "defects": {
                "category": recordRow["defect_category"],
                "rotPct": recordRow["defect_rot_pct"],
                "scarPct": recordRow["defect_scar_pct"],
            },
            "images": {},
        }

        kinds = str(recordRow["image_kinds"] or "")
        for imageKind in (imageKey for imageKey in kinds.split(",") if imageKey):
            record["images"][imageKind] = (
                f"{mediaBase}/media/records/{record['id']}/{imageKind}"
            )

        if recordRow["pick_x"] is not None:
            record["pick"] = {
                "x": recordRow["pick_x"],
                "y": recordRow["pick_y"],
                "z": recordRow["pick_z"],
                "angleRad": recordRow["pick_angle_rad"],
            }
        if recordRow["arm_status"]:
            record["armStatus"] = recordRow["arm_status"]

        return record
