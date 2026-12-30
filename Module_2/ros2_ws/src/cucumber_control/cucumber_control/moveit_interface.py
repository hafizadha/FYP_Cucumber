#!/usr/bin/env python3
"""Send arm plans to MoveIt and gripper commands to its trajectory controller.

Use pose goals for picking and fixed joint poses for scanning and grade bins."""
from __future__ import annotations

import time

import builtin_interfaces.msg
import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from rclpy.action import ActionClient
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    BoundingVolume,
    Constraints,
    MotionPlanRequest,
    OrientationConstraint,
    PlanningOptions,
    PositionConstraint,
)
from shape_msgs.msg import SolidPrimitive

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


FRAME_ID = "base_link"

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
# left_gripper_joint is a <mimic> of right_gripper_joint (single servo 8), so
# only the right joint is commanded.
GRIPPER_JOINTS = ["right_gripper_joint"]

# Hardcoded joint poses. "scanning" is the demo controller's scan
# pose; "rest" is the shutdown pose; "sort_to_bin_*" are the physical drop
# positions over each grade bin. Only the cucumber grasp uses IK (computed from
# perception); everything else is one of these named joint poses.
ARM_POSES = {
    "rest": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning": [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    # Forward-facing "detect" pose from the CocoaBot SRDF (radians).
    "detect": [0.0, 0.35, -0.55, -0.2, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920, 0.3491, 0.0698],
}

GRIPPER_POSES = {
    "open": [0.7],
    "partial_open": [0.35],
    "close": [0.0],
}

_MOVEIT_SUCCESS = 1  # moveit_msgs/MoveItErrorCodes.SUCCESS


class MoveItInterface:
    def __init__(
        self,
        node,
        arm_group: str = "arm_group",
        ee_link: str = "tcp_link",
        move_action: str = "/move_action",
        gripper_action: str = "/gripper_group_controller/follow_joint_trajectory",
        velocity_scaling: float = 0.3,
        accel_scaling: float = 0.3,
        stop_event=None,
    ) -> None:
        self._node = node
        self._arm_group = arm_group
        self._ee_link = ee_link
        self._vel = float(velocity_scaling)
        self._acc = float(accel_scaling)
        self._stop_event = stop_event
        self.motion_settled = True
        self._arm_jtc = ActionClient(node, FollowJointTrajectory, '/arm_group_controller/follow_joint_trajectory')

        self._move = ActionClient(node, MoveGroup, move_action)
        self._gripper = ActionClient(node, FollowJointTrajectory, gripper_action)

    # Lifecycle

    def wait_for_servers(self, timeout: float = 120.0) -> bool:
        self._node.get_logger().info("Waiting for MoveIt /move_action ...")
        if not self._wait_server(self._move, timeout):
            self._node.get_logger().error(
                f"MoveIt /move_action unavailable after {timeout:.0f}s"
            )
            return False
        self._node.get_logger().info("Waiting for gripper JTC ...")
        if not self._wait_server(self._gripper, timeout):
            self._node.get_logger().error(
                f"Gripper JTC unavailable after {timeout:.0f}s"
            )
            return False
        return True

    def _stopping(self) -> bool:
        return self._stop_event is not None and self._stop_event.is_set()

    def _wait_server(self, client, timeout: float, cleanup: bool = False) -> bool:
        deadline = time.monotonic() + timeout
        while rclpy.ok() and (cleanup or not self._stopping()):
            if client.wait_for_server(timeout_sec=min(0.2, max(0.0, deadline - time.monotonic()))):
                return True
            if time.monotonic() >= deadline:
                break
        return False

    def _wait_future(self, future, timeout: float | None, cleanup: bool = False) -> bool:
        deadline = None if timeout is None else time.monotonic() + timeout
        while rclpy.ok() and not future.done():
            if not cleanup and self._stopping():
                return False
            if deadline is not None and time.monotonic() >= deadline:
                return False
            rclpy.spin_once(self._node, timeout_sec=0.1)
        return future.done()

    def _execute_goal(self, client, goal, timeout, cleanup=False):
        """Wait for completion; cancel and confirm before allowing another move."""
        if not self.motion_settled or (not cleanup and self._stopping()):
            return None
        self.motion_settled = False
        sent = client.send_goal_async(goal)
        # An unacknowledged goal could still execute. Do not issue another goal
        # unless it was rejected or its action result is known.
        if not self._wait_future(sent, 10.0, cleanup=True):
            self._node.get_logger().error("Action acknowledgement timed out; motion state unknown.")
            return None
        handle = sent.result()
        if handle is None:
            return None
        if not handle.accepted:
            self.motion_settled = True
            self._node.get_logger().error("Action goal rejected.")
            return None
        result = handle.get_result_async()
        if not self._wait_future(result, timeout, cleanup=cleanup):
            cancel = handle.cancel_goal_async()
            self._wait_future(cancel, 3.0, cleanup=True)
            self.motion_settled = (
                self._wait_future(result, 5.0, cleanup=True)
                and self._terminal_result(result.result())
            )
            if not self.motion_settled:
                self._node.get_logger().error("Action cancellation not confirmed; refusing further motion.")
            return None
        response = result.result()
        self.motion_settled = self._terminal_result(response)
        return response.result if self.motion_settled else None

    @staticmethod
    def _terminal_result(response) -> bool:
        return response is not None and response.status in (
            GoalStatus.STATUS_SUCCEEDED, GoalStatus.STATUS_CANCELED, GoalStatus.STATUS_ABORTED,
        )

    # Pose goal (PositionConstraint + OrientationConstraint)

    def plan_to_pose(
        self,
        pose: PoseStamped,
        pos_tol: float = 0.01,
        ang_tol: float = 0.1,
        constrain_orientation: bool = True,
        plan_only: bool = False,
        attempts: int = 10,
        plan_time: float = 5.0,
    ) -> bool:
        """Plan + execute the arm group to ``pose`` (frame from ``pose.header``)."""
        p = pose.pose.position
        self._node.get_logger().info(
            f"[pose] -> ({p.x:.3f}, {p.y:.3f}, {p.z:.3f}) "
            f"in {pose.header.frame_id or FRAME_ID}"
        )

        request = MotionPlanRequest()
        request.group_name = self._arm_group
        request.num_planning_attempts = attempts
        request.allowed_planning_time = plan_time
        request.max_velocity_scaling_factor = self._vel
        request.max_acceleration_scaling_factor = self._acc
        request.goal_constraints.append(
            self._pose_constraints(pose, pos_tol, ang_tol, constrain_orientation)
        )
        return self._send(request, plan_only)

    def plan_to_joints(
        self,
        names: list,
        values: list,
        tolerance: float = 0.01,
        group: str | None = None,
        plan_only: bool = False,
        timeout: float | None = None,
        cleanup: bool = False,
    ) -> bool:
        """Plan + execute a named joint configuration (scanning/rest/...)."""
        from moveit_msgs.msg import JointConstraint

        self._node.get_logger().info(
            f"[joints] {[round(v, 3) for v in values]}"
        )
        request = MotionPlanRequest()
        request.group_name = group or self._arm_group
        request.num_planning_attempts = 10
        request.allowed_planning_time = 5.0
        request.max_velocity_scaling_factor = self._vel
        request.max_acceleration_scaling_factor = self._acc
        constraints = Constraints()
        for name, value in zip(names, values):
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = float(value)
            jc.tolerance_above = tolerance
            jc.tolerance_below = tolerance
            jc.weight = 1.0
            constraints.joint_constraints.append(jc)
        request.goal_constraints.append(constraints)
        return self._send(request, plan_only, timeout, cleanup)

    def arm_to(self, name: str, plan_only: bool = False) -> bool:
        return self.plan_to_joints(
            ARM_JOINTS, ARM_POSES[name], group=self._arm_group, plan_only=plan_only
        )

    # Constraints

    def _pose_constraints(
        self, pose: PoseStamped, pos_tol: float, ang_tol: float,
        constrain_orientation: bool,
    ) -> Constraints:
        frame = pose.header.frame_id or FRAME_ID

        position_constraint = PositionConstraint()
        position_constraint.header.frame_id = frame
        position_constraint.link_name = self._ee_link
        bounding_volume = BoundingVolume()
        sphere = SolidPrimitive()
        sphere.type = SolidPrimitive.SPHERE
        sphere.dimensions = [float(pos_tol)]
        bounding_volume.primitives = [sphere]
        bounding_volume.primitive_poses = [pose.pose]
        position_constraint.constraint_region = bounding_volume
        position_constraint.weight = 1.0

        constraints = Constraints()
        constraints.position_constraints = [position_constraint]

        if constrain_orientation:
            orientation_constraint = OrientationConstraint()
            orientation_constraint.header.frame_id = frame
            orientation_constraint.link_name = self._ee_link
            orientation_constraint.orientation = pose.pose.orientation
            orientation_constraint.absolute_x_axis_tolerance = float(ang_tol)
            orientation_constraint.absolute_y_axis_tolerance = float(ang_tol)
            orientation_constraint.absolute_z_axis_tolerance = float(ang_tol)
            orientation_constraint.weight = 1.0
            constraints.orientation_constraints = [orientation_constraint]

        return constraints

    # Gripper and direct arm trajectories

    def gripper(self, state: str, duration: float = 1.0, timeout: float = 5.0,
                cleanup: bool = False) -> bool:
        positions = GRIPPER_POSES.get(state)
        if positions is None:
            self._node.get_logger().error(f"Unknown gripper state '{state}'")
            return False
        return self.gripper_to(positions, duration, timeout, cleanup)

    def gripper_to(self, positions, duration: float = 1.0, timeout: float = 5.0,
                   cleanup: bool = False) -> bool:
        return self._trajectory(self._gripper, GRIPPER_JOINTS, positions, duration, timeout, cleanup)

    def home_gripper(self, state: str, duration: float, cleanup: bool = False) -> bool:
        if not self._wait_server(self._gripper, 3.0, cleanup):
            self._node.get_logger().warn("Gripper controller unavailable.")
            return False
        return self.gripper(state, duration, cleanup=cleanup)

    def return_to_rest(self, positions, duration: float) -> bool:
        if not self._wait_server(self._arm_jtc, 3.0, cleanup=True):
            self._node.get_logger().warn("Arm controller unavailable; falling back to MoveIt.")
            if not self._wait_server(self._move, 2.0, cleanup=True):
                return False
            return self.plan_to_joints(ARM_JOINTS, positions, group="arm_group", timeout=2.0, cleanup=True)
        return self._trajectory(self._arm_jtc, ARM_JOINTS, positions, duration, 5.0, True)

    def _trajectory(self, client, joints, positions, duration, timeout, cleanup):
        goal = FollowJointTrajectory.Goal()
        trajectory = JointTrajectory()
        trajectory.joint_names = joints
        point = JointTrajectoryPoint()
        point.positions = [float(v) for v in positions]
        sec = int(duration)
        point.time_from_start = builtin_interfaces.msg.Duration(
            sec=sec, nanosec=int((duration - sec) * 1e9)
        )
        trajectory.points = [point]
        goal.trajectory = trajectory
        result = self._execute_goal(client, goal, duration + timeout, cleanup)
        return result is not None and result.error_code == FollowJointTrajectory.Result.SUCCESSFUL

    def _send(self, req: MotionPlanRequest, plan_only: bool, timeout=None, cleanup=False) -> bool:
        goal = MoveGroup.Goal()
        goal.request = req
        options = PlanningOptions()
        options.plan_only = bool(plan_only)
        options.replan = True
        options.replan_attempts = 3
        goal.planning_options = options
        result = self._execute_goal(self._move, goal, timeout, cleanup)
        ok = result is not None and result.error_code.val == _MOVEIT_SUCCESS
        self._node.get_logger().info("MoveIt done" if ok else "MoveIt failed or stopped")
        return ok
