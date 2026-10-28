#!/usr/bin/env python3
"""moveit_interface — plan/execute to Cartesian poses and named joint poses.

Two motion styles:

* ``plan_to_pose`` — IK to a Cartesian pose (``PositionConstraint`` +
  ``OrientationConstraint``). Used only to reach/grasp the cucumber.
* ``arm_to`` / ``plan_to_joints`` — plan to a hardcoded named joint pose
  (``scanning``, ``rest``, ``sort_to_bin_<grade>``).

No planning scene is published: the arm only plans to a pose or a joint pose,
and the drop positions are hardcoded joint poses rather than Cartesian bins.

The interface wraps a caller-owned :class:`rclpy.node.Node`; it creates its action
clients on that node. All calls block until the MoveIt/JTC action completes (the
node is spun internally), so callers must **not** already be spinning the node in
another executor.
"""
from __future__ import annotations

import builtin_interfaces.msg
import rclpy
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

# Hardcoded joint poses. "scanning" is the arm_home/sort_controller startup
# pose; "rest" is the shutdown pose; "sort_to_bin_*" are the physical drop
# positions over each grade bin. Only the cucumber grasp uses IK (computed from
# perception); everything else is one of these named joint poses.
ARM_POSES = {
    "rest": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning": [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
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
    ) -> None:
        self._node = node
        self._arm_group = arm_group
        self._ee_link = ee_link
        self._vel = float(velocity_scaling)
        self._acc = float(accel_scaling)

        self._move = ActionClient(node, MoveGroup, move_action)
        self._gripper = ActionClient(node, FollowJointTrajectory, gripper_action)

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def wait_for_servers(self, timeout: float = 120.0) -> bool:
        self._node.get_logger().info("Waiting for MoveIt /move_action ...")
        if not self._move.wait_for_server(timeout_sec=timeout):
            self._node.get_logger().error(
                f"MoveIt /move_action unavailable after {timeout:.0f}s"
            )
            return False
        self._node.get_logger().info("Waiting for gripper JTC ...")
        if not self._gripper.wait_for_server(timeout_sec=timeout):
            self._node.get_logger().error(
                f"Gripper JTC unavailable after {timeout:.0f}s"
            )
            return False
        return True

    # ── pose goal (PositionConstraint + OrientationConstraint) ────────────────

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

        req = MotionPlanRequest()
        req.group_name = self._arm_group
        req.num_planning_attempts = attempts
        req.allowed_planning_time = plan_time
        req.max_velocity_scaling_factor = self._vel
        req.max_acceleration_scaling_factor = self._acc
        req.goal_constraints.append(
            self._pose_constraints(pose, pos_tol, ang_tol, constrain_orientation)
        )
        return self._send(req, plan_only)

    def plan_to_joints(
        self,
        names: list,
        values: list,
        tolerance: float = 0.01,
        group: str | None = None,
        plan_only: bool = False,
    ) -> bool:
        """Plan + execute a named joint configuration (scanning/rest/...)."""
        from moveit_msgs.msg import JointConstraint

        self._node.get_logger().info(
            f"[joints] {[round(v, 3) for v in values]}"
        )
        req = MotionPlanRequest()
        req.group_name = group or self._arm_group
        req.num_planning_attempts = 10
        req.allowed_planning_time = 5.0
        req.max_velocity_scaling_factor = self._vel
        req.max_acceleration_scaling_factor = self._acc
        constraints = Constraints()
        for name, value in zip(names, values):
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = float(value)
            jc.tolerance_above = tolerance
            jc.tolerance_below = tolerance
            jc.weight = 1.0
            constraints.joint_constraints.append(jc)
        req.goal_constraints.append(constraints)
        return self._send(req, plan_only)

    def arm_to(self, name: str, plan_only: bool = False) -> bool:
        return self.plan_to_joints(
            ARM_JOINTS, ARM_POSES[name], group=self._arm_group, plan_only=plan_only
        )

    # ── constraints ───────────────────────────────────────────────────────────

    def _pose_constraints(
        self, pose: PoseStamped, pos_tol: float, ang_tol: float,
        constrain_orientation: bool,
    ) -> Constraints:
        frame = pose.header.frame_id or FRAME_ID

        pc = PositionConstraint()
        pc.header.frame_id = frame
        pc.link_name = self._ee_link
        bv = BoundingVolume()
        sphere = SolidPrimitive()
        sphere.type = SolidPrimitive.SPHERE
        sphere.dimensions = [float(pos_tol)]
        bv.primitives = [sphere]
        bv.primitive_poses = [pose.pose]
        pc.constraint_region = bv
        pc.weight = 1.0

        constraints = Constraints()
        constraints.position_constraints = [pc]

        if constrain_orientation:
            oc = OrientationConstraint()
            oc.header.frame_id = frame
            oc.link_name = self._ee_link
            oc.orientation = pose.pose.orientation
            oc.absolute_x_axis_tolerance = float(ang_tol)
            oc.absolute_y_axis_tolerance = float(ang_tol)
            oc.absolute_z_axis_tolerance = float(ang_tol)
            oc.weight = 1.0
            constraints.orientation_constraints = [oc]

        return constraints

    # ── gripper (JTC, 2-joint) ────────────────────────────────────────────────

    def gripper(self, state: str, duration: float = 1.0, timeout: float = 5.0) -> bool:
        positions = GRIPPER_POSES.get(state)
        if positions is None:
            self._node.get_logger().error(f"Unknown gripper state '{state}'")
            return False
        self._node.get_logger().info(f"[gripper] -> {state}")
        return self.gripper_to(positions, duration=duration, timeout=timeout)

    def gripper_to(
        self, positions, duration: float = 1.0, timeout: float = 5.0
    ) -> bool:
        """Drive both gripper fingers to explicit joint values (JTC)."""
        goal = FollowJointTrajectory.Goal()
        traj = JointTrajectory()
        traj.joint_names = GRIPPER_JOINTS
        pt = JointTrajectoryPoint()
        pt.positions = [float(v) for v in positions]
        sec = int(duration)
        pt.time_from_start = builtin_interfaces.msg.Duration(
            sec=sec, nanosec=int((duration - sec) * 1e9)
        )
        traj.points = [pt]
        goal.trajectory = traj

        send_future = self._gripper.send_goal_async(goal)
        rclpy.spin_until_future_complete(self._node, send_future)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self._node.get_logger().error("Gripper JTC goal rejected")
            return False
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self._node, result_future, timeout_sec=duration + timeout)
        if not result_future.done():
            handle.cancel_goal_async()
            self._node.get_logger().error("Gripper JTC result timed out")
            return False
        code = result_future.result().result.error_code
        ok = code == FollowJointTrajectory.Result.SUCCESSFUL
        self._node.get_logger().info(
            "  -> done" if ok else f"  -> gripper failed (JTC {code})"
        )
        return ok

    # ── internals ─────────────────────────────────────────────────────────────

    def _send(self, req: MotionPlanRequest, plan_only: bool) -> bool:
        goal = MoveGroup.Goal()
        goal.request = req
        opts = PlanningOptions()
        opts.plan_only = bool(plan_only)
        opts.replan = True
        opts.replan_attempts = 3
        goal.planning_options = opts


        send_future = self._move.send_goal_async(goal)
        rclpy.spin_until_future_complete(self._node, send_future)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self._node.get_logger().error("MoveIt goal rejected")
            return False
        
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self._node, result_future)
        if not result_future.done():
            handle.cancel_goal_async()
            self._node.get_logger().error("MoveIt result timed out")
            return False

        
        code = result_future.result().result.error_code.val
        ok = code == _MOVEIT_SUCCESS
        self._node.get_logger().info(
            "  -> done" if ok else f"  -> MoveIt failed ({code})"
        )
        return ok
