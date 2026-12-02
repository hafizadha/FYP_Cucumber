"""Fingertip geometry and controller behaviour without robot hardware."""
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from cucumber_control import arm_ik
@pytest.fixture
def controller_class():
    # Robot action messages are optional on a laptop; geometry tests still run.
    pytest.importorskip("control_msgs.action")
    pytest.importorskip("cucumber_msgs.msg")
    from cucumber_control.autonomous_controller import AutonomousController
    return AutonomousController


def test_closed_fingertips_use_joint_origins():
    expected = (np.array([.033, .020514, -.04675]) + arm_ik.LEFT_FINGERTIP_XYZ
                + np.array([.033701, -.01948, -.04675]) + arm_ik.RIGHT_FINGERTIP_XYZ) / 2
    np.testing.assert_allclose(arm_ik.fingertip_midpoint(0), expected)


def test_open_fingertips_rotate_in_opposite_directions():
    opening = .7
    c, s = np.cos(opening), np.sin(opening)
    left_rotation = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    right_rotation = left_rotation.T
    expected = (np.array([.033, .020514, -.04675]) + left_rotation @ arm_ik.LEFT_FINGERTIP_XYZ
                + np.array([.033701, -.01948, -.04675]) + right_rotation @ arm_ik.RIGHT_FINGERTIP_XYZ) / 2
    np.testing.assert_allclose(arm_ik.fingertip_midpoint(opening), expected)
    np.testing.assert_allclose(expected, [.161259, .005296, -.031750], atol=1e-6)


@pytest.mark.parametrize('bad', [[1, 2], [1, 2, 3, 4], [[1, 2, 3]], [0, np.nan, 0], [0, 0, np.inf]])
def test_reject_invalid_fingertip_coordinates(bad):
    with pytest.raises(ValueError):
        arm_ik.fingertip_midpoint(.7, left_tip=bad)
    with pytest.raises(ValueError):
        arm_ik.fingertip_midpoint(.7, right_tip=bad)
    with pytest.raises(ValueError):
        arm_ik.solve_ik([.3, 0, .2], grasp_point_link5=bad)


def test_reject_invalid_opening():
    with pytest.raises(ValueError):
        arm_ik.fingertip_midpoint(np.nan)


def test_grasp_point_rotates_with_arm_but_not_tcp_joint():
    point = arm_ik.fingertip_midpoint(.7)
    angles = arm_ik.SCANNING_POSE.copy()
    start = arm_ik.fk_grasp_position(angles, point)
    angles[0] += .3
    rotation = np.array([[np.cos(.3), -np.sin(.3), 0], [np.sin(.3), np.cos(.3), 0], [0, 0, 1]])
    np.testing.assert_allclose(arm_ik.fk_grasp_position(angles, point), rotation @ start)
    before = arm_ik.fk_grasp_position(angles, point)
    angles[5] = .9
    np.testing.assert_array_equal(arm_ik.fk_grasp_position(angles, point), before)
    angles[4] = .4
    assert not np.allclose(arm_ik.fk_grasp_position(angles, point), before)


@pytest.mark.parametrize('fixed', [{4: 0., 5: 0.}, {4: .4, 5: -.3}])
def test_fingertip_ik_reaches_target_with_fixed_joints(fixed):
    point = arm_ik.fingertip_midpoint(.7)
    known_angles = np.array([.2, 1.2, -1.3, -.6, fixed[4], fixed[5]])
    target = arm_ik.fk_grasp_position(known_angles, point)
    angles, ok = arm_ik.solve_ik(target, seed=arm_ik.SCANNING_POSE, fixed=fixed, grasp_point_link5=point)
    assert ok
    np.testing.assert_allclose(arm_ik.fk_grasp_position(angles, point), target, atol=1e-5)
    assert angles[4] == fixed[4] and angles[5] == fixed[5]
    assert np.all(angles >= arm_ik.ARM_JOINT_LIMITS[:, 0])
    assert np.all(angles <= arm_ik.ARM_JOINT_LIMITS[:, 1])


def test_unreachable_fingertip_target_fails():
    _, ok = arm_ik.solve_ik([10, 10, 10], grasp_point_link5=arm_ik.fingertip_midpoint(.7))
    assert not ok


def test_default_tcp_path_is_unchanged():
    target = [.4, .1, .25]
    a, ok_a = arm_ik.solve_ik(target)
    b, ok_b = arm_ik.solve_ik(target, grasp_point_link5=None)
    assert ok_a and ok_b
    np.testing.assert_array_equal(a, b)


def test_controller_passes_fingertip_point_to_solver(monkeypatch, controller_class):
    point = arm_ik.fingertip_midpoint(.7)
    solver = Mock(return_value=(np.zeros(6), True))
    monkeypatch.setattr(arm_ik, 'solve_ik', solver)
    node = SimpleNamespace(_scan=np.zeros(6), _ik_fixed={4: 0., 5: 0.},
                           _grasp_point_link5=point, get_logger=Mock(return_value=Mock()))
    assert controller_class._ik_joints(node, .3, .1, .2) == [0.] * 6
    np.testing.assert_array_equal(solver.call_args.kwargs['grasp_point_link5'], point)
    solver.return_value = (np.zeros(6), False)
    assert controller_class._ik_joints(node, .3, .1, .2) is None


@pytest.mark.parametrize('ik_failed', [False, True])
def test_controller_approach_and_grasp_sequence(ik_failed, controller_class):
    node = SimpleNamespace(_approach_z=.06, _ik_joints=Mock(side_effect=[None if ik_failed else [1.]*6, [2.]*6]),
                           get_logger=Mock(return_value=Mock()), _stop=Event(),
                           _gripper_open=.7, _gripper_close=-.08,
                           _gripper_to=Mock(return_value=True), _arm_to_joints=Mock(return_value=True),
                           _arm_to=Mock(return_value=True))
    grade = SimpleNamespace(grade='A', pick_xyz=SimpleNamespace(x=.3, y=.1, z=.2))
    assert controller_class._sort(node, grade) is not ik_failed
    np.testing.assert_allclose(node._ik_joints.call_args_list[0].args, [.3, .1, .26])
    np.testing.assert_allclose(node._ik_joints.call_args_list[1].args, [.3, .1, .2])
    if ik_failed:
        node._gripper_to.assert_not_called()
        node._arm_to_joints.assert_not_called()
        node._arm_to.assert_not_called()
    else:
        assert [call.args[1] for call in node._arm_to_joints.call_args_list] == ['pre-grasp', 'grasp']
        assert [call.args[0] for call in node._gripper_to.call_args_list] == [.7, -.08, .7]
        node._arm_to.assert_called_once_with('sort_to_bin_a')
