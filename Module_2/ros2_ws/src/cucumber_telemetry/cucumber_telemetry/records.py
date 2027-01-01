"""ROS-free helpers that assemble a dashboard ``CucumberRecord``.

The dashboard (`cucumber-dashboard/src/types.ts`) consumes a camelCase JSON
object. Keeping the assembly here (no rclpy import) means the mapping from the
ROS grading outputs to the dashboard contract can be unit-tested without a ROS
context, mirroring ``cucumber_perception.stability`` / ``cucumber_control
.pose_utils``.
"""
from __future__ import annotations

import math
import time
from datetime import datetime, timezone

# Dashboard arm status enum (types.ts).
ARM_IDLE = "IDLE"
ARM_GRADING = "GRADING"
ARM_SORTING = "SORTING"


def safeNumber(value, default: float = 0.0) -> float:
    """Coerce ``value`` to a finite float (NaN/Inf/None -> ``default``).

    ``json.dumps`` would emit the non-standard ``NaN``/``Infinity`` tokens which
    ``JSON.parse`` in the browser rejects, so every numeric field is sanitised.
    """
    try:
        rawFlag = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(rawFlag):
        return float(default)
    return rawFlag


def straightnessFromRatio(ratio) -> float:
    """Dashboard curvature.straightness = 1 - ratio, clamped to [0, 1]."""
    return max(0.0, min(1.0, 1.0 - safeNumber(ratio)))


def isoFromStamp(seconds, nanoseconds, now: float | None = None) -> str:
    """ISO-8601 UTC timestamp from a ROS stamp (falls back to wall-clock)."""
    if not seconds and not nanoseconds:
        timestamp = time.time() if now is None else now
    else:
        timestamp = float(seconds) + float(nanoseconds) * 1e-9
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def cleanFlags(flags) -> list[str]:
    cleanedFlags: list[str] = []
    for rawFlag in flags or []:
        flagText = str(rawFlag)
        if flagText and flagText not in cleanedFlags:
            cleanedFlags.append(flagText)
    return cleanedFlags


def buildRecord(
    *,
    recordId: str,
    timestamp: str,
    grade: str,
    confidence,
    flags,
    curvature: dict | None = None,
    colour: dict | None = None,
    defects: dict | None = None,
    pick: dict | None = None,
    armStatus: str | None = None,
    images: dict | None = None,
) -> dict:
    """Assemble one ``CucumberRecord`` dict ready to be JSON-encoded.

    ``curvature`` keys: ``ratio``, ``category``, ``spine_length_px``.
    ``colour`` keys: ``grade``, ``green_pct``, ``yellow_pct``, ``glare_pct``.
    ``defects`` keys: ``category``, ``rot_pct``, ``scar_pct``.
    ``pick`` keys: ``x``, ``y``, ``z``, ``angle_rad``.
    """
    curvature = curvature or {}
    colour = colour or {}
    defects = defects or {}

    ratio = safeNumber(curvature.get("ratio"))
    record: dict = {
        "id": str(recordId),
        "timestamp": str(timestamp),
        "grade": str(grade).strip().upper(),
        "confidence": safeNumber(confidence),
        "flags": cleanFlags(flags),
        "curvature": {
            "ratio": ratio,
            "category": str(curvature.get("category", "UNKNOWN")),
            "spineLengthPx": safeNumber(curvature.get("spine_length_px")),
            "straightness": straightnessFromRatio(ratio),
        },
        "colour": {
            "grade": str(colour.get("grade", "UNKNOWN")),
            "greenPct": safeNumber(colour.get("green_pct")),
            "yellowPct": safeNumber(colour.get("yellow_pct")),
            "glarePct": safeNumber(colour.get("glare_pct")),
        },
        "defects": {
            "category": str(defects.get("category", "UNKNOWN")),
            "rotPct": safeNumber(defects.get("rot_pct")),
            "scarPct": safeNumber(defects.get("scar_pct")),
        },
        "images": dict(images or {}),
    }

    if pick is not None:
        record["pick"] = {
            "x": safeNumber(pick.get("x")),
            "y": safeNumber(pick.get("y")),
            "z": safeNumber(pick.get("z")),
            "angleRad": safeNumber(pick.get("angle_rad")),
        }
    if armStatus:
        record["armStatus"] = str(armStatus)

    return record
