#!/usr/bin/env python3
"""moveit_interface — plan/execute to Cartesian poses and named joint poses.

Generalises ``agrobot_scene/pick_place.py`` so the sort controller can plan to a
**pose** (``PositionConstraint`` + ``OrientationConstraint``) instead of replaying
hardcoded joint configurations (PLAN.md: "no hardcoded joints for pick/grasp").

The interface wraps a caller-owned :class:`rclpy.node.Node`; it creates its action
clients and planning-scene publisher on that node. All calls block until the
MoveIt/JTC action completes (the node is spun internally), so callers must **not**
already be spinning the node in another executor.

Scene geometry mirrors ``agrobot_scene/scene_setup.py`` (table + 3 bins).
"""
from __future__ import annotations

import time

import builtin_interfaces.msg
import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.action import ActionClient
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    AllowedCollisionMatrix,
    BoundingVolume,
    CollisionObject,
    Constraints,
    MotionPlanRequest,
    ObjectColor,
    OrientationConstraint,
    PlanningOptions,
    PlanningScene,
    PositionConstraint,
)
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import ColorRGBA

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


# ── Scene geometry (kept in sync with agrobot_scene/scene_setup.py) ───────────
FRAME_ID = "base_link"
TABLE_X = 0.53
TABLE_Y = 0.01
TABLE_Z = 0.00
TABLE_LENGTH = 0.6
TABLE_WIDTH = 1.0
TABLE_THICK = 0.01
BIN_L, BIN_W, BIN_H = 0.23, 0.15, 0.1
BINS = [
    {"name": "grade_a", "color": (0.20, 0.65, 0.20, 1.0), "x_offset": -0.10, "y_offset": 0.30},
    {"name": "grade_b", "color": (0.95, 0.85, 0.10, 1.0), "x_offset": 0.15, "y_offset": 0.30},
    {"name": "grade_c", "color": (0.85, 0.10, 0.10, 1.0), "x_offset": -0.10, "y_offset": -0.30},
]
# Bin opening centre (x, y) and the top-surface height in base_link.
BIN_CENTRES = {
    b["name"]: (TABLE_X + b["x_offset"], TABLE_Y + b["y_offset"]) for b in BINS
}
BIN_TOP_Z = TABLE_Z + BIN_H

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
# The gripper is a single actuated servo: left_gripper_joint is a URDF mimic of
# right_gripper_joint, and cocoabot's gripper_group_controller only owns the
# right joint. Command the right joint alone (left follows automatically).
GRIPPER_JOINTS = ["right_gripper_joint"]

# Named joint poses (mirror agrobot.srdf). The flow uses only "scanning" (the
# arm_home startup pose) and "rest"; there is no "grading" pose anymore.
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
        # Hard cap on a single MoveIt result wait (prevents a hung node).
        self._result_timeout = 60.0

        self._move = ActionClient(node, MoveGroup, move_action)
        self._gripper = ActionClient(node, FollowJointTrajectory, gripper_action)
        self._scene_pub = node.create_publisher(PlanningScene, "/planning_scene", 10)

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def wait_for_servers(
        self, timeout: float = 120.0, require_gripper: bool = True
    ) -> bool:
        self._node.get_logger().info("Waiting for MoveIt /move_action ...")
        if not self._move.wait_for_server(timeout_sec=timeout):
            self._node.get_logger().error("MoveIt /move_action unavailable")
            return False
        if require_gripper:
            self._node.get_logger().info("Waiting for gripper JTC ...")
            if not self._gripper.wait_for_server(timeout_sec=timeout):
                self._node.get_logger().error("Gripper JTC unavailable")
                return False
        return True

    # ── pose goal (PositionConstraint + OrientationConstraint) ────────────────

    def plan_to_pose(
        self,
        pose: PoseStamped,
        pos_tol: float = 0.01,
        ang_tol: float = 0.1,
        constrain_orientation: bool = False,
        plan_only: bool = False,
        attempts: int = 4,
        plan_time: float = 4.0,
        pipeline_id: str = "ompl",
        planner_id: str = "RRTConnectkConfigDefault",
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
        req.pipeline_id = pipeline_id
        req.planner_id = planner_id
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
        tolerance: float = 0.02,
        group: str | None = None,
        plan_only: bool = False,
        attempts: int = 4,
        plan_time: float = 4.0,
    ) -> bool:
        """Plan + execute a named joint configuration (scanning/rest/...)."""
        from moveit_msgs.msg import JointConstraint

        self._node.get_logger().info(
            f"[joints] {[round(v, 3) for v in values]}"
        )
        req = MotionPlanRequest()
        req.group_name = group or self._arm_group
        req.num_planning_attempts = attempts
        req.allowed_planning_time = plan_time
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

    # ── plan-only IK (direct-drive mode) ──────────────────────────────────────

    def plan_pose_trajectory(
        self,
        pose: PoseStamped,
        pos_tol: float = 0.01,
        ang_tol: float = 0.1,
        constrain_orientation: bool = False,
        attempts: int = 4,
        plan_time: float = 4.0,
    ) -> list[dict[str, float]] | None:
        """Plan (no execution) to ``pose`` and return the planned joint waypoints.

        Used by the direct-drive path: MoveIt still does the IK + collision
        planning (so the collision-free path is preserved), but *we* execute on
        the servos instead of ros2_control. Returns a list of
        ``{joint_name: position}`` waypoints (one per trajectory point), or
        ``None`` if no plan was found.
        """
        p = pose.pose.position
        self._node.get_logger().info(
            f"[plan] -> ({p.x:.3f}, {p.y:.3f}, {p.z:.3f}) "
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
        result = self._plan(req)
        if result is None:
            return None
        jt = result.planned_trajectory.joint_trajectory
        if not jt.points:
            self._node.get_logger().error("[plan] empty trajectory")
            return None
        names = list(jt.joint_names)
        return [
            {n: float(pos) for n, pos in zip(names, pt.positions)}
            for pt in jt.points
        ]

    def _plan(self, req: MotionPlanRequest):
        """Send a plan-only MotionPlanRequest; return the MoveGroup result."""
        goal = MoveGroup.Goal()
        goal.request = req
        opts = PlanningOptions()
        opts.plan_only = True
        opts.replan = True
        opts.replan_attempts = 3
        goal.planning_options = opts

        send_future = self._move.send_goal_async(goal)
        rclpy.spin_until_future_complete(self._node, send_future, timeout_sec=30.0)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self._node.get_logger().error("MoveIt goal rejected")
            return None
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(
            self._node, result_future, timeout_sec=self._result_timeout
        )
        if not result_future.done():
            handle.cancel_goal_async()
            self._node.get_logger().error("MoveIt plan timed out")
            return None
        result = result_future.result().result
        if result.error_code.val != _MOVEIT_SUCCESS:
            self._node.get_logger().warn(
                f"  -> no plan ({result.error_code.val})"
            )
            return None
        return result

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

    # ── planning scene ────────────────────────────────────────────────────────

    def publish_scene(self, settle: float = 0.5) -> None:
        objects, colors = [], []
        objects.append(self._box(
            "table", TABLE_X, TABLE_Y, TABLE_Z - TABLE_THICK / 2.0,
            TABLE_LENGTH, TABLE_WIDTH, TABLE_THICK,
        ))
        colors.append(self._color("table", 0.60, 0.40, 0.20))
        bin_z = TABLE_Z + BIN_H / 2.0
        for b in BINS:
            objects.append(self._box(
                b["name"], TABLE_X + b["x_offset"], TABLE_Y + b["y_offset"],
                bin_z, BIN_L, BIN_W, BIN_H,
            ))
            colors.append(self._color(b["name"], *b["color"]))
        scene = PlanningScene()
        scene.is_diff = True
        scene.world.collision_objects = objects
        scene.object_colors = colors
        self._scene_pub.publish(scene)
        self._node.get_logger().info("Scene published: table + bins")
        time.sleep(settle)
        self.allow_table_collisions()

    def allow_table_collisions(self, settle: float = 0.3) -> None:
        """Let arm/gripper links enter the table volume (otherwise pick is rejected)."""
        scene = PlanningScene()
        scene.is_diff = True
        acm = AllowedCollisionMatrix()
        acm.default_entry_names = ["table"]
        acm.default_entry_values = [True]
        scene.allowed_collision_matrix = acm
        self._scene_pub.publish(scene)
        self._node.get_logger().info("ACM: table marked as always-allowed.")
        time.sleep(settle)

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
        rclpy.spin_until_future_complete(self._node, send_future, timeout_sec=30.0)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self._node.get_logger().error("MoveIt goal rejected")
            return False
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(
            self._node, result_future, timeout_sec=self._result_timeout
        )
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

    @staticmethod
    def _box(name, x, y, z, lx, ly, lz) -> CollisionObject:
        obj = CollisionObject()
        obj.id = name
        obj.header.frame_id = FRAME_ID
        prim = SolidPrimitive()
        prim.type = SolidPrimitive.BOX
        prim.dimensions = [lx, ly, lz]
        pose = PoseStamped()
        pose.header.frame_id = FRAME_ID
        pose.pose.position.x = x
        pose.pose.position.y = y
        pose.pose.position.z = z
        pose.pose.orientation.w = 1.0
        obj.primitives = [prim]
        obj.primitive_poses = [pose.pose]
        obj.operation = CollisionObject.ADD
        return obj

    @staticmethod
    def _color(name, r, g, b, a=1.0) -> ObjectColor:
        c = ObjectColor()
        c.id = name
        c.color = ColorRGBA(r=float(r), g=float(g), b=float(b), a=float(a))
        return c
