#!/usr/bin/env python3
"""moveit_smoke — plan the arm to an arbitrary base_link xyz (IK check).

PLAN.md Week 3 verification: "Verify MoveIt solves IK and the arm reaches an
arbitrary xyz." Run after ``demo.launch.py`` (MoveIt up):

    ros2 run cucumber_control moveit_smoke --xyz 0.5 0.0 0.25
    ros2 run cucumber_control moveit_smoke            # default point

The TCP is given a gripper-down orientation (roll=pi) with optional yaw.
"""
from __future__ import annotations

import argparse

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions

from cucumber_control.moveit_interface import FRAME_ID, MoveItInterface
from cucumber_control.pose_utils import down_yaw_quaternion


def _pose(x, y, z, yaw, roll) -> PoseStamped:
    p = PoseStamped()
    p.header.frame_id = FRAME_ID
    p.pose.position.x = float(x)
    p.pose.position.y = float(y)
    p.pose.position.z = float(z)
    qx, qy, qz, qw = down_yaw_quaternion(yaw, roll)
    p.pose.orientation.x = qx
    p.pose.orientation.y = qy
    p.pose.orientation.z = qz
    p.pose.orientation.w = qw
    return p


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--xyz", nargs=3, type=float, metavar=("X", "Y", "Z"),
                        default=[0.5, 0.0, 0.25])
    parser.add_argument("--yaw", type=float, default=0.0)
    parser.add_argument("--roll", type=float, default=3.14159)
    parser.add_argument("--no-orientation", action="store_true",
                        help="Position-only goal (no orientation constraint).")
    args, _ = parser.parse_known_args()

    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = Node("moveit_smoke")
    iface = MoveItInterface(node)
    try:
        if not iface.wait_for_servers():
            node.get_logger().error("MoveIt/gripper servers unavailable.")
            return
        x, y, z = args.xyz
        pose = _pose(x, y, z, args.yaw, args.roll)
        ok = iface.plan_to_pose(
            pose,
            constrain_orientation=not args.no_orientation,
        )
        node.get_logger().info("IK smoke test: " + ("REACHED" if ok else "FAILED"))
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
