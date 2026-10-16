"""Analytic forward + numeric inverse kinematics for the cocoabot arm.

Pure NumPy (no ROS imports) so it can be unit-tested in isolation, mirroring
``pose_utils`` / ``stability``.

The arm (``final_arm.urdf``) is a 6R cobot:

    joint_1     revolute  axis z   (base yaw)
    joint_2     revolute  axis y   (shoulder pitch)
    joint_3     revolute  axis -x  (elbow pitch, parallel to y)
    joint_4     revolute  axis -y  (wrist pitch, parallel to y)
    joint_5     revolute  axis x   (forearm roll)
    tcp_joint   revolute  axis z   (wrist yaw)

``solve_ik`` targets the TCP position ``(x, y, z)`` in ``base_link`` by solving
for the first four joints (yaw + the three parallel pitch joints) with a damped
least-squares step on a finite-difference Jacobian, keeping ``joint_5`` /
``tcp_joint`` at fixed values (gripper roll/yaw) — a deliberately *simple* IK
for the demo. ``move_group`` is never involved, so there is no planning scene
or collision checking.
"""
from __future__ import annotations

import numpy as np

# (origin xyz, rpy, axis) of each joint, taken verbatim from final_arm.urdf.
_JOINT_DEFS = [
    ([0.0, 0.0, 0.0627], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]),           # joint_1
    ([0.0, 0.0, 0.058], [0.0, 0.0, 0.0], [0.0, 1.0, 0.0]),            # joint_2
    ([-0.291, 0.0, 0.0], [1.5708, 0.0, -1.5708], [-1.0, 0.0, 0.0]),   # joint_3
    ([5e-5, 0.043049, -0.29], [-1.5708, 1.5708, 0.0], [0.0, -1.0, 0.0]),  # joint_4
    ([0.0947, -1.9981e-5, -5.0149e-5], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]),  # joint_5
    ([0.125, 0.0, -0.03], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]),          # tcp_joint
]

ARM_JOINT_NAMES = [
    "joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint",
]

# (lower, upper) joint limits in radians (final_arm.urdf).
ARM_JOINT_LIMITS = np.array([
    [-1.57, 1.57], [0.0, 3.142], [-3.142, 0.0],
    [-1.57, 1.57], [-1.57, 1.57], [-1.57, 1.57],
])

# Named poses (radians). "detect" points the camera forward at a cucumber held
# in front (matches cocoabot's SRDF <group_state name="detect">).
DETECT_POSE = np.array([0.0, 0.35, -0.55, -0.2, 0.0, 0.0])
SCANNING_POSE = np.array([0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0])


def _rot(rpy) -> np.ndarray:
    r, p, y = rpy
    rz = np.array([
        [np.cos(y), -np.sin(y), 0.0],
        [np.sin(y), np.cos(y), 0.0],
        [0.0, 0.0, 1.0],
    ])
    ry = np.array([
        [np.cos(p), 0.0, np.sin(p)],
        [0.0, 1.0, 0.0],
        [-np.sin(p), 0.0, np.cos(p)],
    ])
    rx = np.array([
        [1.0, 0.0, 0.0],
        [0.0, np.cos(r), -np.sin(r)],
        [0.0, np.sin(r), np.cos(r)],
    ])
    return rz @ ry @ rx


def _tf(origin, rpy) -> np.ndarray:
    m = np.eye(4)
    m[:3, :3] = _rot(rpy)
    m[:3, 3] = np.asarray(origin, dtype=float)
    return m


def _axis_rot(axis, angle) -> np.ndarray:
    ax = np.asarray(axis, dtype=float)
    ax = ax / np.linalg.norm(ax)
    a = float(angle)
    c, s = np.cos(a), np.sin(a)
    c1 = 1.0 - c
    x, y, z = ax
    m = np.eye(4)
    m[:3, :3] = np.array([
        [c + x * x * c1, x * y * c1 - z * s, x * z * c1 + y * s],
        [y * x * c1 + z * s, c + y * y * c1, y * z * c1 - x * s],
        [z * x * c1 - y * s, z * y * c1 + x * s, c + z * z * c1],
    ])
    return m


def fk(angles) -> np.ndarray:
    """Return the 4x4 TCP (tcp_link) pose for the 6 joint angles (radians)."""
    m = np.eye(4)
    for (origin, rpy, axis), ang in zip(_JOINT_DEFS, angles):
        m = m @ _tf(origin, rpy) @ _axis_rot(axis, ang)
    return m


def fk_position(angles) -> np.ndarray:
    """Return the TCP position ``(x, y, z)`` in ``base_link``."""
    return fk(angles)[:3, 3]


def solve_ik(
    target,
    seed=None,
    fixed=None,
    max_iter=300,
    tol=1e-5,
    damping=0.01,
    step_h=1e-5,
) -> tuple[np.ndarray, bool]:
    """Solve the TCP position IK for a target ``(x, y, z)`` in ``base_link``.

    Solves the first four joints (base yaw + the three parallel pitch joints)
    with damped least squares on a finite-difference Jacobian. Joints listed in
    ``fixed`` (dict index->radians) are held constant — default pins ``joint_5``
    and ``tcp_joint`` at zero (gripper roll/yaw).

    Returns ``(angles, ok)`` where ``angles`` is the 6-joint solution and ``ok``
    is ``True`` if the position residual fell below ``tol``.
    """
    if fixed is None:
        fixed = {4: 0.0, 5: 0.0}

    q = np.array(seed if seed is not None else DETECT_POSE, dtype=float)
    for i, v in fixed.items():
        q[i] = float(v)

    variable = [i for i in range(6) if i not in fixed]
    target = np.asarray(target, dtype=float)
    limits = ARM_JOINT_LIMITS

    for _ in range(max_iter):
        residual = target - fk_position(q)
        if np.linalg.norm(residual) < tol:
            return q, True

        jac = np.zeros((3, len(variable)))
        for k, i in enumerate(variable):
            q_plus = q.copy()
            q_plus[i] += step_h
            jac[:, k] = (fk_position(q_plus) - fk_position(q)) / step_h

        # Damped least squares for the underdetermined 3 x n system.
        a = jac @ jac.T + damping * np.eye(3)
        step = jac.T @ np.linalg.solve(a, residual)

        q[variable] += step
        np.clip(q, limits[:, 0], limits[:, 1], out=q)
        for i, v in fixed.items():
            q[i] = float(v)

    return q, False
