=from __future__ import annotations

import math

# End-effector pointing straight down (roll = pi) with identity yaw. Adjust the
# roll via the ``grasp_roll`` param if the TCP frame convention differs.
DOWN_ROLL = math.pi


def rpyToQuaternion(
    roll: float, pitch: float, yaw: float
) -> tuple[float, float, float, float]:
    #Extrinsic XYZ (ROS convention) roll/pitch/yaw -> (x, y, z, w)
    cosHalfRoll, sinHalfRoll = math.cos(roll * 0.5), math.sin(roll * 0.5)
    cosHalfPitch, sinHalfPitch = math.cos(pitch * 0.5), math.sin(pitch * 0.5)
    cosHalfYaw, sinHalfYaw = math.cos(yaw * 0.5), math.sin(yaw * 0.5)
    return (
        sinHalfRoll * cosHalfPitch * cosHalfYaw - cosHalfRoll * sinHalfPitch * sinHalfYaw,
        cosHalfRoll * sinHalfPitch * cosHalfYaw + sinHalfRoll * cosHalfPitch * sinHalfYaw,
        cosHalfRoll * cosHalfPitch * sinHalfYaw - sinHalfRoll * sinHalfPitch * cosHalfYaw,
        cosHalfRoll * cosHalfPitch * cosHalfYaw + sinHalfRoll * sinHalfPitch * sinHalfYaw,
    )


def downYawQuaternion(yaw: float, roll: float = DOWN_ROLL) -> tuple[float, float, float, float]:
    return rpyToQuaternion(roll, 0.0, yaw)


def isValidPick(positionX: float, positionY: float, positionZ: float, epsilon: float = 1e-6) -> bool:
    if not all(math.isfinite(coordinate) for coordinate in (positionX, positionY, positionZ)):
        return False
    return not (abs(positionX) < epsilon and abs(positionY) < epsilon and abs(positionZ) < epsilon)


def clampZ(positionZ: float, trayZ: float, tolerance: float) -> float:
    return max(trayZ - tolerance, min(trayZ + tolerance, positionZ))


def actionableGrade(
    grade: str,
    confidence: float,
    flags,
    positionX: float,
    positionY: float,
    positionZ: float,
    confidenceFloor: float,
) -> tuple[bool, str]:
    if "no_grasp" in (flags or []):
        return False, "no_grasp"
    if confidence < confidenceFloor:
        return False, "low_confidence"
    if str(grade).strip().upper() not in {"A", "B", "C"}:
        return False, "unknown_grade"
    if not isValidPick(positionX, positionY, positionZ):
        return False, "invalid_pick"
    return True, ""
