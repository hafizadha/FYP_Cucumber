"""Unit tests for the ROS-free grasp/sort pose math (Week 3)."""
import math

from cucumber_control import pose_utils as pu


def test_rpy_identity():
    x, y, z, w = pu.rpy_to_quaternion(0.0, 0.0, 0.0)
    assert (x, y, z, w) == (0.0, 0.0, 0.0, 1.0)


def test_down_orientation_is_roll_pi():
    x, y, z, w = pu.down_yaw_quaternion(0.0)
    assert math.isclose(x, 1.0, abs_tol=1e-9)
    assert math.isclose(y, 0.0, abs_tol=1e-9)
    assert math.isclose(z, 0.0, abs_tol=1e-9)
    assert math.isclose(w, 0.0, abs_tol=1e-9)


def test_down_yaw_rotation_swaps_x_y():
    # roll=pi, yaw=pi/2 -> q = (cos(pi/4), sin(pi/4), 0, 0)
    x, y, z, w = pu.down_yaw_quaternion(math.pi / 2)
    assert math.isclose(x, math.cos(math.pi / 4), abs_tol=1e-9)
    assert math.isclose(y, math.sin(math.pi / 4), abs_tol=1e-9)
    assert math.isclose(z, 0.0, abs_tol=1e-9)
    assert math.isclose(w, 0.0, abs_tol=1e-9)


def test_grade_to_bin():
    assert pu.grade_to_bin("A") == "grade_a"
    assert pu.grade_to_bin("b") == "grade_b"
    assert pu.grade_to_bin("c") == "grade_c"
    assert pu.grade_to_bin("X") is None


def test_offset_and_clamp():
    assert pu.offset_position(1, 2, 3, 0.1, -0.2, 0.3) == (1.1, 1.8, 3.3)
    assert pu.clamp_z(0.5, tray_z=0.0, tol=0.03) == 0.03
    assert pu.clamp_z(-0.5, tray_z=0.0, tol=0.03) == -0.03
    assert pu.clamp_z(0.01, tray_z=0.0, tol=0.03) == 0.01


def test_is_valid_pick():
    assert pu.is_valid_pick(0.5, 0.0, 0.2)
    assert not pu.is_valid_pick(0.0, 0.0, 0.0)
    assert not pu.is_valid_pick(float("nan"), 0.1, 0.2)
    assert not pu.is_valid_pick(float("inf"), 0.1, 0.2)


def test_actionable_grade_gate():
    good = pu.actionable_grade("A", 0.9, [], 0.5, 0.0, 0.2, 0.5)
    assert good == (True, "")
    assert pu.actionable_grade("A", 0.9, ["no_grasp"], 0.5, 0.0, 0.2, 0.5) == (
        False, "no_grasp",
    )
    assert pu.actionable_grade("A", 0.1, [], 0.5, 0.0, 0.2, 0.5)[1] == "low_confidence"
    assert pu.actionable_grade("Z", 0.9, [], 0.5, 0.0, 0.2, 0.5)[1] == "unknown_grade"
    assert pu.actionable_grade("A", 0.9, [], 0.0, 0.0, 0.0, 0.5)[1] == "invalid_pick"
