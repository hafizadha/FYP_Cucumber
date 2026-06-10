#!/usr/bin/env python3
"""
Reset the simulation without relaunching.

What this does:
  1. Clear all scene objects (table, bins).
  2. Close the gripper.
  3. Call /gazebo/reset_world.
  4. Move arm to rest.

Usage:
  ros2 run agrobot_scene reset
"""

import time

import builtin_interfaces.msg
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from std_srvs.srv import Empty

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    CollisionObject,
    Constraints,
    JointConstraint,
    MotionPlanRequest,
    PlanningOptions,
    PlanningScene,
)

FRAME_ID    = "base_link"
SCENE_OBJECTS = ["table", "grade_a", "grade_b", "grade_c"]

ARM_JOINTS  = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
REST_VALUES = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
GRIPPER_JOINTS = ["right_gripper_joint", "left_gripper_joint"]
GRIPPER_CLOSE  = [0.0, 0.0]

_RETRIES = 3
_RETRY_DELAY = 0.4


class Reset(Node):

    def __init__(self):
        super().__init__("agrobot_reset")
        self.scene_pub   = self.create_publisher(PlanningScene, "/planning_scene", 10)
        self.move_client = ActionClient(self, MoveGroup, "/move_action")
        self.gripper_jtc = ActionClient(self, FollowJointTrajectory,
                                        "/gripper_group_controller/follow_joint_trajectory")
        self.gz_reset    = self.create_client(Empty, "/reset_world")

        self.get_logger().info("Waiting for /move_action...")
        self.move_client.wait_for_server()
        self.get_logger().info("Waiting for gripper JTC...")
        self.gripper_jtc.wait_for_server()
        self.get_logger().info("Waiting for /reset_world...")
        self.gz_reset.wait_for_service(timeout_sec=10.0)
        # Give the scene publisher time to connect
        time.sleep(1.0)

    # ── scene helpers ─────────────────────────────────────────────────────────

    def _publish_scene(self, scene: PlanningScene, retries: int = _RETRIES):
        for _ in range(retries):
            self.scene_pub.publish(scene)
            time.sleep(_RETRY_DELAY)

    def _remove_world_object(self, name: str):
        """Remove a single collision object from the world."""
        scene = PlanningScene()
        scene.is_diff = True
        co = CollisionObject()
        co.id = name
        co.header.frame_id = FRAME_ID
        co.operation = CollisionObject.REMOVE
        scene.world.collision_objects = [co]
        self._publish_scene(scene)

    def _clear_scene(self):
        """Remove all scene objects (table, bins)."""
        for name in SCENE_OBJECTS:
            self._remove_world_object(name)
        self.get_logger().info("Planning scene cleared.")

    def _gazebo_reset(self):
        future = self.gz_reset.call_async(Empty.Request())
        rclpy.spin_until_future_complete(self, future)
        self.get_logger().info("Gazebo world reset.")
        time.sleep(0.5)

    # ── motion helpers ────────────────────────────────────────────────────────

    def _gripper_jtc(self, positions):
        """Close/open gripper directly via JTC (both fingers together)."""
        goal = FollowJointTrajectory.Goal()
        traj = JointTrajectory()
        traj.joint_names = GRIPPER_JOINTS
        pt = JointTrajectoryPoint()
        pt.positions = [float(v) for v in positions]
        pt.time_from_start = builtin_interfaces.msg.Duration(sec=1, nanosec=0)
        traj.points = [pt]
        goal.trajectory = traj
        send_future = self.gripper_jtc.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, send_future)
        handle = send_future.result()
        if not handle.accepted:
            self.get_logger().error("Gripper JTC goal rejected.")
            return False
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future)
        ok = result_future.result().result.error_code == FollowJointTrajectory.Result.SUCCESSFUL
        self.get_logger().info("  → done." if ok else "  → gripper JTC failed.")
        return ok

    def _move_to(self, group_name, joint_names, values, tolerance=0.01):
        goal = MoveGroup.Goal()
        req = MotionPlanRequest()
        req.group_name = group_name
        req.num_planning_attempts = 10
        req.allowed_planning_time = 5.0
        req.max_velocity_scaling_factor = 0.5
        req.max_acceleration_scaling_factor = 0.5
        constraints = Constraints()
        for name, val in zip(joint_names, values):
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = float(val)
            jc.tolerance_above = tolerance
            jc.tolerance_below = tolerance
            jc.weight = 1.0
            constraints.joint_constraints.append(jc)
        req.goal_constraints.append(constraints)
        opts = PlanningOptions()
        opts.plan_only = False
        opts.replan = True
        opts.replan_attempts = 3
        goal.request = req
        goal.planning_options = opts

        send_future = self.move_client.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, send_future)
        handle = send_future.result()
        if not handle.accepted:
            self.get_logger().error("MoveGroup goal rejected.")
            return False
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future)
        ok = result_future.result().result.error_code.val == 1
        self.get_logger().info("  → done." if ok else "  → failed.")
        return ok

    # ── main sequence ─────────────────────────────────────────────────────────

    def run(self):
        self.get_logger().info("── 1. clear planning scene ──")
        self._clear_scene()

        self.get_logger().info("── 2. close gripper ──")
        self._gripper_jtc(GRIPPER_CLOSE)

        self.get_logger().info("── 3. reset Gazebo world ──")
        self._gazebo_reset()

        self.get_logger().info("── 4. return arm to rest ──")
        self._move_to("arm_group", ARM_JOINTS, REST_VALUES)

        self.get_logger().info("✓ Reset complete. Ready to run pick_place again.")


def main():
    rclpy.init()
    node = Reset()
    try:
        node.run()
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
