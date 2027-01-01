from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

GRADE_KEYS = ("A", "B", "C")
CURVATURE_KEYS = ("STRAIGHT", "CROOKED")
COLOUR_KEYS = ("A", "B", "C", "UNKNOWN")
DEFECT_KEYS = ("A", "B", "C", "UNKNOWN")


def _parseTimestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    timestampText = str(value).strip()
    if not timestampText:
        return None
    if timestampText.endswith("Z"):
        timestampText = f"{timestampText[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(timestampText)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parseFlags(value: Any) -> list[str]:
    try:
        parsed = json.loads(value or "[]")
    except (TypeError, ValueError):
        return []
    return [str(flag) for flag in parsed] if isinstance(parsed, list) else []


def _countCategories(
    records: list[tuple[datetime, sqlite3.Row]],
    field: str,
    keys: tuple[str, ...],
) -> dict[str, int]:
    counts = {key: 0 for key in keys}
    for _, recordRow in records:
        value = str(recordRow[field] or "UNKNOWN").upper()
        if field == "curvature_category" and value not in CURVATURE_KEYS:
            value = "UNKNOWN"
        counts[value] = counts.get(value, 0) + 1
    return counts


def _average(
    records: list[tuple[datetime, sqlite3.Row]], field: str, digits: int = 2
) -> float:
    if not records:
        return 0.0
    total = sum(float(recordRow[field] or 0.0) for _, recordRow in records)
    return round(total / len(records), digits)


def _fetchRecordRows(databasePath: Path) -> list[sqlite3.Row]:
    with closing(sqlite3.connect(databasePath, timeout=5.0)) as connection:
        connection.row_factory = sqlite3.Row
        return connection.execute(
            """
            SELECT timestamp, grade, confidence, flags,
                   curvature_ratio, curvature_category, curvature_straightness,
                   colour_grade, colour_green_pct, colour_yellow_pct,
                   colour_glare_pct,
                   defect_category, defect_rot_pct, defect_scar_pct,
                   pick_x, arm_status
            FROM records
            ORDER BY timestamp ASC
            """
        ).fetchall()


def computeAnalytics(store: Any, days: int = 7) -> dict[str, Any]:
    """Aggregate the stored grading records into dashboard analytics."""
    days = max(0, min(int(days), 3650))
    currentTime = datetime.now(timezone.utc)

    if days > 0:
        startDate = currentTime.date() - timedelta(days=days - 1)
        cutoff = datetime.combine(startDate, time.min, tzinfo=timezone.utc)
    else:
        startDate = None
        cutoff = None

    records: list[tuple[datetime, sqlite3.Row]] = []
    for recordRow in _fetchRecordRows(Path(store.path)):
        timestamp = _parseTimestamp(recordRow["timestamp"])
        if timestamp is None:
            continue
        if cutoff is not None and timestamp < cutoff:
            continue
        records.append((timestamp, recordRow))

    total = len(records)

    gradeCounts = {key: 0 for key in GRADE_KEYS}
    for _, recordRow in records:
        grade = str(recordRow["grade"] or "").upper()
        if grade in gradeCounts:
            gradeCounts[grade] += 1

    lowConfidence = 0
    incomplete = 0
    withPick = 0
    defectRecords = 0
    for _, recordRow in records:
        flags = _parseFlags(recordRow["flags"])
        if "low_confidence" in flags:
            lowConfidence += 1
        if "incomplete_analysis" in flags:
            incomplete += 1
        if recordRow["pick_x"] is not None:
            withPick += 1
        if recordRow["defect_rot_pct"] > 0 or recordRow["defect_scar_pct"] > 0:
            defectRecords += 1

    if days > 0 and startDate is not None:
        dates = [
            startDate + timedelta(days=offset) for offset in range(days)
        ]
    else:
        dates = sorted({timestamp.date() for timestamp, _ in records})

    timeline: dict[str, dict[str, float]] = {
        date.isoformat(): {"total": 0, "A": 0, "B": 0, "C": 0, "confidence": 0.0}
        for date in dates
    }
    for timestamp, recordRow in records:
        key = timestamp.date().isoformat()
        entry = timeline.get(key)
        if entry is None:
            continue
        entry["total"] += 1
        grade = str(recordRow["grade"] or "").upper()
        if grade in GRADE_KEYS:
            entry[grade] += 1
        entry["confidence"] += float(recordRow["confidence"] or 0.0)

    timelinePoints = []
    for key in sorted(timeline):
        entry = timeline[key]
        count = int(entry["total"])
        timelinePoints.append(
            {
                "date": key,
                "total": count,
                "A": int(entry["A"]),
                "B": int(entry["B"]),
                "C": int(entry["C"]),
                "averageConfidence": round(entry["confidence"] / count, 4)
                if count
                else 0.0,
            }
        )

    histogram = [
        {"bucket": f"{index * 10}-{index * 10 + 10}%", "count": 0}
        for index in range(10)
    ]
    for _, recordRow in records:
        confidence = max(0.0, min(0.999999, float(recordRow["confidence"] or 0.0)))
        histogram[min(int(confidence * 10), 9)]["count"] += 1

    return {
        "rangeDays": days,
        "generatedAt": currentTime.isoformat(),
        "totals": {
            "records": total,
            "gradeCounts": gradeCounts,
            "averageConfidence": _average(records, "confidence", 4),
            "lowConfidence": lowConfidence,
            "incomplete": incomplete,
            "withPick": withPick,
            "defects": defectRecords,
        },
        "averages": {
            "confidence": _average(records, "confidence", 4),
            "curvatureRatio": _average(records, "curvature_ratio", 4),
            "straightness": _average(records, "curvature_straightness", 4),
            "greenPct": _average(records, "colour_green_pct"),
            "yellowPct": _average(records, "colour_yellow_pct"),
            "glarePct": _average(records, "colour_glare_pct"),
            "rotPct": _average(records, "defect_rot_pct"),
            "scarPct": _average(records, "defect_scar_pct"),
        },
        "distributions": {
            "curvature": _countCategories(records, "curvature_category", CURVATURE_KEYS),
            "colour": _countCategories(records, "colour_grade", COLOUR_KEYS),
            "defects": _countCategories(records, "defect_category", DEFECT_KEYS),
        },
        "timeline": timelinePoints,
        "confidenceHistogram": histogram,
    }
