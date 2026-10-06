#!/usr/bin/env python3
"""
Drive the arm motion cycle via MoveIt's MoveGroup action.

Flow:
  rest -> grading -> [scene published] -> open gripper -> approach (pick)
       -> close gripper -> sort_to_bin_{a|b|c} -> open gripper -> grading

The scene (table / bins) is published AFTER the arm reaches grading so that
the rest->grading plan starts from a collision-free state (the arm at
rest=zeros lies flat at table level; adding the table before that plan
causes MoveIt to reject the start state).

Usage (after launching `demo.launch.py` — no need to run scene_setup separately):
  ros2 run agrobot_scene pick_place           # defaults to bin A
  ros2 run agrobot_scene pick_place --bin b
  ros2 run agrobot_scene pick_place --bin c
"""

import argparse
import time

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import ColorRGBA

import builtin_interfaces.msg

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    AllowedCollisionMatrix,
    CollisionObject,
    Constraints,
    JointConstraint,
    MotionPlanRequest,
    ObjectColor,
    PlanningOptions,
    PlanningScene,
)


# ── Scene geometry (kept in sync with scene_setup.py) ────────────────────────
FRAME_ID     = "base_link"
TABLE_X      = 0.53
TABLE_Y      = 0.01
TABLE_Z      = 0.00
TABLE_LENGTH = 0.6
TABLE_WIDTH  = 1.0
TABLE_THICK  = 0.01
BIN_L, BIN_W, BIN_H = 0.23, 0.15, 0.1
BINS = [
    {"name": "grade_a", "color": (0.20, 0.65, 0.20, 1.0), "x_offset": -0.10, "y_offset":  0.30},
    {"name": "grade_b", "color": (0.95, 0.85, 0.10, 1.0), "x_offset":  0.15, "y_offset":  0.30},
    {"name": "grade_c", "color": (0.85, 0.10, 0.10, 1.0), "x_offset": -0.10, "y_offset": -0.30},
]


def _make_box(name, x, y, z, lx, ly, lz):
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


def _color(name, r, g, b, a=1.0):
    c = ObjectColor()
    c.id = name
    c.color = ColorRGBA(r=float(r), g=float(g), b=float(b), a=float(a))
    return c


# ── Joint name groups (must match the URDF / SRDF) ────────────────────────────

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
GRIPPER_JOINTS = ["right_gripper_joint", "left_gripper_joint"]


# ── Joint values per named pose (mirror what's in agrobot.srdf) ──────────────

ARM_POSES = {
    "rest":          [0.0,   0.0,    0.0,    0.0,   0.0, 0.0],
    "scanning":      [0.0,   1.0821, -1.2043, -1.1345, 0.0, 0.0],
    "grading":       [0.0,   1.6057, -1.6232, -1.4661, 0.0, 0.0],
    "pick":          [0.0,   2.0420, -1.6057, -0.8378, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [ 0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920,  0.3491,  0.0698],
}

GRIPPER_POSES = {
    "open":         [0.7, 0.7],
    "partial_open": [0.35, 0.35],
    "close":        [0.3, 0.3],
}


class PickPlace(Node):

    def __init__(self):
        super().__init__("pick_place")

        self.move_client   = ActionClient(self, MoveGroup, "/move_action")
        self.gripper_jtc   = ActionClient(self, FollowJointTrajectory,
                                          "/gripper_group_controller/follow_joint_trajectory")
        self.scene_pub     = self.create_publisher(PlanningScene, "/planning_scene", 10)

        self.get_logger().info("Waiting for /move_action server...")
        self.move_client.wait_for_server()
        self.get_logger().info("Waiting for gripper JTC server...")
        self.gripper_jtc.wait_for_server()
        self.get_logger().info("Ready.")

        # Give the planning-scene publisher a moment to connect
        time.sleep(1.0)

    # ── MoveIt motion ─────────────────────────────────────────────────────────

    def move_to(self, group_name: str, joint_names: list, values: list,
                tolerance: float = 0.01) -> bool:
        """Plan + execute to the given joint configuration. Blocks until done."""
        self.get_logger().info(
            f"[{group_name}] moving to {[round(v, 3) for v in values]}"
        )

        goal_msg = MoveGroup.Goal()

        req = MotionPlanRequest()
        req.group_name = group_name
        req.num_planning_attempts = 10
        req.allowed_planning_time = 5.0
        req.max_velocity_scaling_factor = 0.5
        req.max_acceleration_scaling_factor = 0.5

        constraints = Constraints()
        for name, value in zip(joint_names, values):
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = float(value)
            jc.tolerance_above = tolerance
            jc.tolerance_below = tolerance
            jc.weight = 1.0
            constraints.joint_constraints.append(jc)
        req.goal_constraints.append(constraints)

        opts = PlanningOptions()
        opts.plan_only = False
        opts.replan = True
        opts.replan_attempts = 3

        goal_msg.request = req
        goal_msg.planning_options = opts

        send_future = self.move_client.send_goal_async(goal_msg)
        rclpy.spin_until_future_complete(self, send_future)
        goal_handle = send_future.result()

        if not goal_handle.accepted:
            self.get_logger().error("MoveGroup goal rejected")
            return False

        result_future = goal_handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future)
        result = result_future.result().result

        error_code = result.error_code.val
        if error_code == 1:  # SUCCESS
            self.get_logger().info("  → done")
            return True
        else:
            self.get_logger().error(f"  → failed (MoveIt error code {error_code})")
            return False

    # ── Convenience wrappers ──────────────────────────────────────────────────

    def arm_to(self, name: str) -> bool:
        return self.move_to("arm_group", ARM_JOINTS, ARM_POSES[name])

    def gripper(self, state: str) -> bool:
        """Send open/close directly to the gripper JTC — bypasses MoveIt planning
        so both fingers (right + left) are commanded in one trajectory."""
        positions = GRIPPER_POSES[state]
        self.get_logger().info(f"[gripper] → {state} {positions}")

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
            self.get_logger().error("Gripper JTC goal rejected")
            return False
        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self, result_future)
        code = result_future.result().result.error_code
        ok = (code == FollowJointTrajectory.Result.SUCCESSFUL)
        self.get_logger().info("  → done" if ok else f"  → failed (JTC error {code})")
        return ok

    # ── Scene setup (called after arm reaches grading) ────────────────────────

    def setup_scene(self) -> None:
        objects, colors = [], []
        objects.append(_make_box("table", TABLE_X, TABLE_Y,
                                 TABLE_Z - TABLE_THICK / 2.0,
                                 TABLE_LENGTH, TABLE_WIDTH, TABLE_THICK))
        colors.append(_color("table", 0.60, 0.40, 0.20))
        bin_z = TABLE_Z + BIN_H / 2.0
        for b in BINS:
            objects.append(_make_box(b["name"],
                                     TABLE_X + b["x_offset"],
                                     TABLE_Y + b["y_offset"],
                                     bin_z, BIN_L, BIN_W, BIN_H))
            colors.append(_color(b["name"], *b["color"]))
        scene = PlanningScene()
        scene.is_diff = True
        scene.world.collision_objects = objects
        scene.object_colors = colors
        self.scene_pub.publish(scene)
        self.get_logger().info("Scene published: table + bins")
        time.sleep(0.5)

        # Allow gripper/arm links to enter the table collision volume —
        # without this MoveIt rejects the pick approach trajectory.
        self._allow_pick_collisions()

    def _allow_pick_collisions(self) -> None:
        scene = PlanningScene()
        scene.is_diff = True
        acm = AllowedCollisionMatrix()
        acm.default_entry_names  = ["table"]
        acm.default_entry_values = [True]
        scene.allowed_collision_matrix = acm
        self.scene_pub.publish(scene)
        self.get_logger().info("ACM: table marked as always-allowed.")
        time.sleep(0.3)

    # ── Top-level workflow ────────────────────────────────────────────────────

    def run(self, target_bin: str) -> bool:
        bin_pose = f"sort_to_bin_{target_bin}"
        if bin_pose not in ARM_POSES:
            self.get_logger().error(f"Unknown bin '{target_bin}', use a/b/c")
            return False

        steps = [
            ("1. rest → grading",         lambda: self.arm_to("grading")),
            # Scene published AFTER arm clears table level — arm at rest
            # (all-zero) lies at table height, so we must not add the table
            # collision object until the arm has moved clear of it.
            ("2. setup scene",            lambda: (self.setup_scene(), True)[1]),
            ("3. open gripper",           lambda: self.gripper("open")),
            ("4. approach (pick)",        lambda: self.arm_to("pick")),
            ("5. close gripper",          lambda: self.gripper("close")),
            (f"6. sort to bin {target_bin.upper()}",
                                          lambda: self.arm_to(bin_pose)),
            ("7. open gripper",           lambda: self.gripper("open")),
            # NOT "rest" — rest pose lies flat at table level and collides
            # with the table that's now in the planning scene.
            ("8. return to grading",      lambda: self.arm_to("grading")),
        ]

        for label, action in steps:
            self.get_logger().info(f"── {label} ──")
            ok = action()
            if not ok:
                self.get_logger().error(f"Aborted at step: {label}")
                return False

        self.get_logger().info("✓ Motion cycle complete.")
        return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bin", default="a", choices=["a", "b", "c"],
                        help="Target bin: a (close), b (middle), c (far)")
    args, _ = parser.parse_known_args()

    rclpy.init()
    node = PickPlace()
    try:
        node.run(args.bin)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
