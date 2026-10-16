"""Unit tests for the analytic FK + numeric IK (ROS-free)."""
import numpy as np

from cucumber_control import arm_ik


def test_fk_detect_pose_position():
    pos = arm_ik.fk_position(arm_ik.DETECT_POSE)
    # detect pose TCP is at (0.222, 0.0, 0.290) — check to 3 decimals.
    assert np.allclose(pos, [0.222, 0.0, 0.290], atol=1e-3)


def test_fk_zero_pose_position():
    pos = arm_ik.fk_position([0.0] * 6)
    assert np.allclose(pos, [0.2187, -0.0001, 0.1337], atol=1e-3)


def test_solve_ik_round_trip():
    target = np.array([0.40, 0.10, 0.25])
    angles, ok = arm_ik.solve_ik(target)
    assert ok
    assert np.allclose(arm_ik.fk_position(angles), target, atol=1e-4)
    # All joints within limits.
    assert np.all(angles >= arm_ik.ARM_JOINT_LIMITS[:, 0] - 1e-9)
    assert np.all(angles <= arm_ik.ARM_JOINT_LIMITS[:, 1] + 1e-9)


def test_solve_ik_keeps_fixed_joints():
    target = np.array([0.35, -0.08, 0.22])
    angles, ok = arm_ik.solve_ik(target, fixed={4: 0.4, 5: -0.3})
    assert ok
    assert angles[4] == 0.4
    assert angles[5] == -0.3


def test_solve_ik_forward_target():
    # A point straight in front of the detect pose must be reachable.
    angles, ok = arm_ik.solve_ik([0.40, 0.0, 0.28])
    assert ok
