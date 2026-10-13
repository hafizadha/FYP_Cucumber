"""Pure geometry helpers for grasp/sort pose math (no ROS imports).

Kept ROS-free so the FSM and pose math can be unit-tested without an rclpy
context (mirrors ``cucumber_perception.stability``).
"""
from __future__ import annotations

import math

# Grade string -> planning-scene bin object id (see moveit_interface / scene_setup).
GRADE_TO_BIN = {"A": "grade_a", "B": "grade_b", "C": "grade_c"}

# End-effector pointing straight down (roll = pi) with identity yaw. Adjust the
# roll via the ``grasp_roll`` param if the TCP frame convention differs.
DOWN_ROLL = math.pi


def rpy_to_quaternion(
    roll: float, pitch: float, yaw: float
) -> tuple[float, float, float, float]:
    """Extrinsic XYZ (ROS convention) roll/pitch/yaw -> (x, y, z, w)."""
    cr, sr = math.cos(roll * 0.5), math.sin(roll * 0.5)
    cp, sp = math.cos(pitch * 0.5), math.sin(pitch * 0.5)
    cy, sy = math.cos(yaw * 0.5), math.sin(yaw * 0.5)
    return (
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
        cr * cp * cy + sr * sp * sy,
    )


def down_yaw_quaternion(yaw: float, roll: float = DOWN_ROLL) -> tuple[float, float, float, float]:
    """Gripper-down orientation rotated by ``yaw`` about the base Z axis."""
    return rpy_to_quaternion(roll, 0.0, yaw)


def offset_position(
    x: float, y: float, z: float, dx: float, dy: float, dz: float,
) -> tuple[float, float, float]:
    return (x + dx, y + dy, z + dz)


def grade_to_bin(grade: str, mapping: dict | None = None) -> str | None:
    """Map a grade string ('A'/'B'/'C') to a bin id, or ``None`` if unknown."""
    return (mapping or GRADE_TO_BIN).get(str(grade).strip().upper())


def is_valid_pick(x: float, y: float, z: float, eps: float = 1e-6) -> bool:
    """False for the all-zero / non-finite placeholder grasp (safety gate)."""
    if not all(math.isfinite(v) for v in (x, y, z)):
        return False
    return not (abs(x) < eps and abs(y) < eps and abs(z) < eps)


def clamp_z(z: float, tray_z: float, tol: float) -> float:
    """Clamp a computed pick height to within ``tol`` of the tray plane."""
    return max(tray_z - tol, min(tray_z + tol, z))


def actionable_grade(
    grade: str,
    confidence: float,
    flags,
    x: float,
    y: float,
    z: float,
    conf_floor: float,
) -> tuple[bool, str]:
    """Return ``(ok, reason)`` — the safety gate before any arm motion.

    ``ok`` is False if the grade is unknown, carries ``no_grasp``, is below the
    confidence floor, or has an invalid/zero pick point. Kept ROS-free so the
    controller's safety rule is unit-tested directly.
    """
    if "no_grasp" in (flags or []):
        return False, "no_grasp"
    if confidence < conf_floor:
        return False, "low_confidence"
    if grade_to_bin(grade) is None:
        return False, "unknown_grade"
    if not is_valid_pick(x, y, z):
        return False, "invalid_pick"
    return True, ""
