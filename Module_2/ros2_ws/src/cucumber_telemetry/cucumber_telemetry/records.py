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
ARM_ERROR = "ERROR"

# Dashboard raises only these two; Extra ROS flags (e.g. no_grasp) are kept as
# free-form strings and rendered as pills by the UI.
KNOWN_FLAGS = ("low_confidence", "incomplete_analysis")


def safe_number(value, default: float = 0.0) -> float:
    """Coerce ``value`` to a finite float (NaN/Inf/None -> ``default``).

    ``json.dumps`` would emit the non-standard ``NaN``/``Infinity`` tokens which
    ``JSON.parse`` in the browser rejects, so every numeric field is sanitised.
    """
    try:
        f = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(f):
        return float(default)
    return f


def straightness_from_ratio(ratio) -> float:
    """Dashboard curvature.straightness = 1 - ratio, clamped to [0, 1]."""
    return max(0.0, min(1.0, 1.0 - safe_number(ratio)))


def iso_from_stamp(sec, nanosec, now: float | None = None) -> str:
    """ISO-8601 UTC timestamp from a ROS stamp (falls back to wall-clock)."""
    if not sec and not nanosec:
        ts = time.time() if now is None else now
    else:
        ts = float(sec) + float(nanosec) * 1e-9
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def clean_flags(flags) -> list[str]:
    out: list[str] = []
    for f in flags or []:
        s = str(f)
        if s and s not in out:
            out.append(s)
    return out


def build_record(
    *,
    record_id: str,
    timestamp: str,
    grade: str,
    confidence,
    flags,
    curvature: dict | None = None,
    colour: dict | None = None,
    defects: dict | None = None,
    pick: dict | None = None,
    arm_status: str | None = None,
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

    ratio = safe_number(curvature.get("ratio"))
    record: dict = {
        "id": str(record_id),
        "timestamp": str(timestamp),
        "grade": str(grade).strip().upper(),
        "confidence": safe_number(confidence),
        "flags": clean_flags(flags),
        "curvature": {
            "ratio": ratio,
            "category": str(curvature.get("category", "UNKNOWN")),
            "spineLengthPx": safe_number(curvature.get("spine_length_px")),
            "straightness": straightness_from_ratio(ratio),
        },
        "colour": {
            "grade": str(colour.get("grade", "UNKNOWN")),
            "greenPct": safe_number(colour.get("green_pct")),
            "yellowPct": safe_number(colour.get("yellow_pct")),
            "glarePct": safe_number(colour.get("glare_pct")),
        },
        "defects": {
            "category": str(defects.get("category", "UNKNOWN")),
            "rotPct": safe_number(defects.get("rot_pct")),
            "scarPct": safe_number(defects.get("scar_pct")),
        },
        "images": dict(images or {}),
    }

    if pick is not None:
        record["pick"] = {
            "x": safe_number(pick.get("x")),
            "y": safe_number(pick.get("y")),
            "z": safe_number(pick.get("z")),
            "angleRad": safe_number(pick.get("angle_rad")),
        }
    if arm_status:
        record["armStatus"] = str(arm_status)

    return record
