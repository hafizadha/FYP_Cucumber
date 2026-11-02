#!/usr/bin/env python3
"""Standalone hardcoded sort loop: scan -> pick -> lift -> sort A/C.

Drives the arm and gripper directly through the hardcoded joint poses using the
ros2_control FollowJointTrajectory action servers. There is NO perception: the
sort target alternates between bin A and bin C every cycle. This is completely
independent of ``demo_controller`` / ``run_demo.sh``; it only moves the robot.

Loop (repeats until Ctrl-C)::

    scanning -> open -> pick -> close -> lift -> sort_to_bin_A -> open -> scanning
    scanning -> open -> pick -> close -> lift -> sort_to_bin_C -> open -> scanning
    ...

Usage (after the arm controllers are already running):

    source /opt/ros/humble/setup.bash
    source install/setup.bash
    python3 run_sort_poses.py                     # loop A/C forever
    python3 run_sort_poses.py --target a          # loop always bin A
    python3 run_sort_poses.py --target c          # loop always bin C
    python3 run_sort_poses.py --once              # one A cycle then exit
    python3 run_sort_poses.py --duration 3 --hold 0.5
"""
from __future__ import annotations

import argparse
import signal
import threading

import builtin_interfaces.msg
import rclpy
from control_msgs.action import FollowJointTrajectory
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
GRIPPER_JOINTS = ["right_gripper_joint"]
ARM_ACTION = "/arm_group_controller/follow_joint_trajectory"
GRIPPER_ACTION = "/gripper_group_controller/follow_joint_trajectory"

# [joint_1, joint_2, joint_3, joint_4, joint_5, tcp_joint] in radians.
POSES = {
    # 0, 62, -69, -65, 0, 0 (deg)
    "scanning": [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    # 0, 121, -111, -53, 0, 0 (deg)
    "pick": [0.0, 2.1118, -1.9373, -0.9250, 0.0, 0.0],
    # 0, 78, -44, 38, 0, 0 (deg)
    "lift": [0.0, 1.3614, -0.7679, 0.6632, 0.0, 0.0],
    # 31, 92, -88, -1, -2, 5 (deg)
    "a": [0.5411, 1.6057, -1.5359, -0.0175, -0.0349, 0.0873],
    # -26, 95, -98, -2, 0, 29 (deg)
    "c": [-0.4538, 1.6581, -1.7104, -0.0349, 0.0, 0.5061],
}

LABELS = {
    "scanning": "scanning",
    "pick": "pick",
    "lift": "lift",
    "a": "sort_to_bin_a",
    "c": "sort_to_bin_c",
}


class SortPoseMover(Node):
    def __init__(self, arm_action: str, gripper_action: str) -> None:
        super().__init__("sort_pose_mover")
        self._arm_client = ActionClient(
            self, FollowJointTrajectory, arm_action
        )
        self._gripper_client = ActionClient(
            self, FollowJointTrajectory, gripper_action
        )
        self._stop = threading.Event()

    def move(
        self,
        client: ActionClient,
        joint_names: list[str],
        values: list[float],
        duration: float,
        label: str,
    ) -> bool:
        self.get_logger().info(
            f"── {label} "
            f"({', '.join(f'{v:.4f}' for v in values)} rad) ──"
        )

        goal = FollowJointTrajectory.Goal()
        traj = JointTrajectory()
        traj.joint_names = joint_names
        pt = JointTrajectoryPoint()
        pt.positions = [float(v) for v in values]
        sec = int(duration)
        pt.time_from_start = builtin_interfaces.msg.Duration(
            sec=sec, nanosec=int((duration - sec) * 1e9)
        )
        traj.points = [pt]
        goal.trajectory = traj

        send_future = client.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, send_future)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self.get_logger().error(f"{label}: JTC goal rejected.")
            return False

        result_future = handle.get_result_async()
        rclpy.spin_until_future_complete(
            self, result_future, timeout_sec=duration + 5.0
        )
        if not result_future.done():
            handle.cancel_goal_async()
            self.get_logger().error(f"{label}: JTC result timed out.")
            return False

        code = result_future.result().result.error_code
        ok = code == FollowJointTrajectory.Result.SUCCESSFUL
        self.get_logger().info(
            f"{label}: {'done' if ok else f'failed (JTC {code})'}"
        )
        return ok

    def arm_to(self, pose: str, duration: float) -> bool:
        return self.move(
            self._arm_client, ARM_JOINTS, POSES[pose], duration, LABELS[pose]
        )

    def gripper_to(self, value: float, duration: float, label: str) -> bool:
        return self.move(
            self._gripper_client, GRIPPER_JOINTS, [value], duration,
            f"gripper {label}",
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Loop scan -> pick -> lift -> sort A/C (hardcoded, no perception)."
    )
    parser.add_argument(
        "--target", default="alternate", choices=["a", "c", "alternate"],
        help="sort target each cycle (default: alternate A then C)",
    )
    parser.add_argument(
        "--duration", type=float, default=3.0,
        help="seconds per arm trajectory (default: 3.0)",
    )
    parser.add_argument(
        "--gripper-duration", type=float, default=1.5,
        help="seconds per gripper trajectory (default: 1.5)",
    )
    parser.add_argument(
        "--gripper-open", type=float, default=0.7,
        help="gripper open position (default: 0.7)",
    )
    parser.add_argument(
        "--gripper-close", type=float, default=-0.08,
        help="gripper close position; negative over-travels for grip force "
             "(default: -0.08, matches demo.yaml)",
    )
    parser.add_argument(
        "--hold", type=float, default=0.5,
        help="seconds to pause at each pose (default: 0.5)",
    )
    parser.add_argument(
        "--once", action="store_true",
        help="run a single cycle then exit instead of looping",
    )
    parser.add_argument(
        "--arm-action", default=ARM_ACTION,
        help=f"arm JTC action name (default: {ARM_ACTION})",
    )
    parser.add_argument(
        "--gripper-action", default=GRIPPER_ACTION,
        help=f"gripper JTC action name (default: {GRIPPER_ACTION})",
    )
    args = parser.parse_args()

    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = SortPoseMover(args.arm_action, args.gripper_action)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: node._stop.set())

    try:
        node.get_logger().info(f"Waiting for arm JTC server '{args.arm_action}' ...")
        if not node._arm_client.wait_for_server(timeout_sec=120.0):
            node.get_logger().error("Arm JTC server unavailable; nothing to do.")
            return
        node.get_logger().info(
            f"Waiting for gripper JTC server '{args.gripper_action}' ..."
        )
        if not node._gripper_client.wait_for_server(timeout_sec=120.0):
            node.get_logger().error("Gripper JTC server unavailable; nothing to do.")
            return

        cycle = 0
        while rclpy.ok() and not node._stop.is_set():
            if args.target == "alternate":
                sort_pose = "a" if cycle % 2 == 0 else "c"
            else:
                sort_pose = args.target
            cycle += 1

            node.get_logger().info(
                f"=== cycle {cycle}: scan -> open -> pick -> close -> lift -> "
                f"sort_to_bin_{sort_pose.upper()} -> open -> scan ==="
            )
            steps = [
                ("scanning", lambda: node.arm_to("scanning", args.duration)),
                ("open", lambda: node.gripper_to(
                    args.gripper_open, args.gripper_duration, "open")),
                ("pick", lambda: node.arm_to("pick", args.duration)),
                ("close", lambda: node.gripper_to(
                    args.gripper_close, args.gripper_duration, "close")),
                ("lift", lambda: node.arm_to("lift", args.duration)),
                (sort_pose, lambda: node.arm_to(sort_pose, args.duration)),
                ("open", lambda: node.gripper_to(
                    args.gripper_open, args.gripper_duration, "open")),
                ("scanning", lambda: node.arm_to("scanning", args.duration)),
            ]

            for label, action in steps:
                if node._stop.is_set():
                    break
                if not action():
                    node.get_logger().error(f"Aborting sort loop at: {label}")
                    return
                if args.hold > 0.0:
                    node._stop.wait(args.hold)

            if args.once:
                break
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
