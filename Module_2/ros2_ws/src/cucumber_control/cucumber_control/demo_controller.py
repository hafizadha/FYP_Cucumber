#!/usr/bin/env python3
"""demo_controller — simplified viva-demo sort loop (all joints hardcoded).

Unlike ``sort_controller`` (which uses MoveIt IK to reach the cucumber), this
node drives the arm **directly** to the ros2_control FollowJointTrajectory
action servers using a fixed sequence of HARDCODED joint poses. move_group is
never called, so there is no IK, no planning scene and no collision checking.

Loop::

    INIT     -> wait /cucumber/system_ready + JTC servers -> move to `scanning`
    SCANNING -> scan_enable=true; wait for a GradeResult (A/B/C, conf >= floor)
    SORTING  -> scan_enable=false; open -> pick -> close -> lift ->
                sort_to_bin_<grade> -> open -> return to `scanning`
             -> SCANNING (next cucumber)

The cucumber is assumed to sit in a FIXED tray slot, so ``pick`` is a constant
joint pose (tune in ``config/demo.yaml``). Vision still runs and only
selects the bin. ``GradeResult.pick_xyz`` is ignored.

Safety: no valid grade => no motion.
"""
from __future__ import annotations

import signal
import threading
import time

import builtin_interfaces.msg
import rclpy
from control_msgs.action import FollowJointTrajectory
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import Bool
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from cucumber_msgs.msg import GradeResult

from cucumber_control.pose_utils import grade_to_bin

# FSM states.
INIT = "INIT"
SCANNING = "SCANNING"
SORTING = "SORTING"
STOPPED = "STOPPED"

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
GRIPPER_JOINTS = ["right_gripper_joint"]


class DemoController(Node):
    def __init__(self) -> None:
        super().__init__("demo_controller")

        self.declare_parameter("scanning", [0.0] * 6)
        self.declare_parameter("pick", [0.0] * 6)
        self.declare_parameter("lift", [0.0] * 6)
        self.declare_parameter("sort_to_bin_a", [0.0] * 6)
        self.declare_parameter("sort_to_bin_b", [0.0] * 6)
        self.declare_parameter("sort_to_bin_c", [0.0] * 6)
        self.declare_parameter("gripper_open", 0.7)
        self.declare_parameter("gripper_close", 0.3)
        self.declare_parameter("arm_move_duration_s", 2.0)
        self.declare_parameter("gripper_move_duration_s", 1.5)
        self.declare_parameter("confidence_floor", 0.5)
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")
        self.declare_parameter("ready_topic", "/cucumber/system_ready")
        self.declare_parameter("wait_for_ready", True)
        self.declare_parameter("ready_timeout_s", 300.0)
        self.declare_parameter("ready_grace_s", 10.0)
        self.declare_parameter(
            "arm_controller_action",
            "/arm_group_controller/follow_joint_trajectory",
        )
        self.declare_parameter(
            "gripper_controller_action",
            "/gripper_group_controller/follow_joint_trajectory",
        )

        def _pose(name: str) -> list[float]:
            return [float(v) for v in self.get_parameter(name).value]

        self._poses = {
            "scanning": _pose("scanning"),
            "pick": _pose("pick"),
            "lift": _pose("lift"),
            "sort_to_bin_a": _pose("sort_to_bin_a"),
            "sort_to_bin_b": _pose("sort_to_bin_b"),
            "sort_to_bin_c": _pose("sort_to_bin_c"),
        }
        self._gripper_open = float(self.get_parameter("gripper_open").value)
        self._gripper_close = float(self.get_parameter("gripper_close").value)
        self._arm_dur = float(self.get_parameter("arm_move_duration_s").value)
        self._grip_dur = float(self.get_parameter("gripper_move_duration_s").value)
        self._conf_floor = float(self.get_parameter("confidence_floor").value)
        self._grade_topic = str(self.get_parameter("grade_topic").value)
        self._scan_enable_topic = str(self.get_parameter("scan_enable_topic").value)
        self._ready_topic = str(self.get_parameter("ready_topic").value)
        self._wait_for_ready = bool(self.get_parameter("wait_for_ready").value)
        self._ready_timeout = float(self.get_parameter("ready_timeout_s").value)
        self._ready_grace = float(self.get_parameter("ready_grace_s").value)
        self._arm_action = str(self.get_parameter("arm_controller_action").value)
        self._gripper_action = str(
            self.get_parameter("gripper_controller_action").value
        )

        # Direct JTC clients (bypass move_group entirely).
        self._arm_client = ActionClient(self, FollowJointTrajectory, self._arm_action)
        self._gripper_client = ActionClient(
            self, FollowJointTrajectory, self._gripper_action
        )

        self._scan_pub = self.create_publisher(Bool, self._scan_enable_topic, 10)
        self._grade: GradeResult | None = None
        self._grade_sub = self.create_subscription(
            GradeResult, self._grade_topic, self._on_grade, 10
        )

        self._ready = False
        self._ready_sub = self.create_subscription(
            Bool, self._ready_topic, self._on_ready, self._ready_qos()
        )

        self._state = INIT
        self._stop = threading.Event()

        self.get_logger().info(
            "demo_controller ready (hardcoded joints, direct JTC, no MoveIt)."
        )

    @staticmethod
    def _ready_qos() -> QoSProfile:
        return QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )

    def _on_ready(self, msg: Bool) -> None:
        if msg.data:
            self._ready = True

    def _on_grade(self, msg: GradeResult) -> None:
        self._grade = msg

    # ── readiness ─────────────────────────────────────────────────────────────

    def _wait_ready(self) -> bool:
        if not self._wait_for_ready:
            return True
        self.get_logger().info(
            f"Waiting for the stack to be READY on '{self._ready_topic}' ..."
        )
        deadline = time.monotonic() + self._ready_timeout
        last = time.monotonic()
        no_pub_since = None
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            now = time.monotonic()
            if self._ready:
                self.get_logger().info("System READY; starting the demo FSM.")
                return True
            if self.count_publishers(self._ready_topic) == 0:
                if no_pub_since is None:
                    no_pub_since = now
                elif now - no_pub_since >= self._ready_grace:
                    self.get_logger().warn(
                        f"no publisher on '{self._ready_topic}'; proceeding "
                        "ungated (waiting for the JTC servers directly)."
                    )
                    return True
            else:
                no_pub_since = None
            if now - last >= 10.0:
                last = now
                self.get_logger().info(
                    f"still waiting for system_ready "
                    f"({now - (deadline - self._ready_timeout):.0f}s) ..."
                )
            if now >= deadline:
                self.get_logger().error(
                    f"system_ready not received within {self._ready_timeout:.0f}s."
                )
                return False
        return False

    # ── direct JTC motion ─────────────────────────────────────────────────────

    def _move_joints(
        self, client: ActionClient, joint_names: list[str], values: list[float],
        duration: float, label: str,
    ) -> bool:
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

    def _arm_to(self, pose: str) -> bool:
        if pose not in self._poses:
            self.get_logger().error(f"Unknown pose '{pose}'.")
            return False
        self.get_logger().info(f"── arm -> {pose} ──")
        return self._move_joints(
            self._arm_client, ARM_JOINTS, self._poses[pose], self._arm_dur, pose
        )

    def _gripper_to(self, value: float, label: str) -> bool:
        return self._move_joints(
            self._gripper_client, GRIPPER_JOINTS, [value], self._grip_dur, label
        )

    def _set_scan(self, enabled: bool) -> None:
        msg = Bool()
        msg.data = bool(enabled)
        self._scan_pub.publish(msg)
        self.get_logger().info(f"scan_enable = {enabled}")

    def _take_grade(self) -> GradeResult | None:
        msg = self._grade
        self._grade = None
        if msg is None:
            return None
        if grade_to_bin(msg.grade) is None:
            self.get_logger().warn(f"Ignoring grade '{msg.grade}' (not A/B/C).")
            return None
        if float(msg.confidence) < self._conf_floor:
            self.get_logger().warn(
                f"Ignoring grade '{msg.grade}' (confidence "
                f"{msg.confidence:.2f} < {self._conf_floor})."
            )
            return None
        return msg

    # ── FSM ───────────────────────────────────────────────────────────────────

    def run(self) -> None:
        if not self._wait_ready():
            self.get_logger().error("System not ready; demo_controller idle.")
            return
        if not self._arm_client.wait_for_server(timeout_sec=120.0):
            self.get_logger().error("Arm JTC server unavailable; demo idle.")
            return
        if not self._gripper_client.wait_for_server(timeout_sec=120.0):
            self.get_logger().error("Gripper JTC server unavailable; demo idle.")
            return

        self._state = INIT
        self.get_logger().info("INIT: moving to 'scanning' pose.")
        if not self._arm_to("scanning"):
            self.get_logger().warn("Could not reach 'scanning'; continuing anyway.")

        while rclpy.ok() and not self._stop.is_set():
            self._state = SCANNING
            self._set_scan(True)
            grade = self._wait_for_grade()
            if grade is None:
                break
            self._state = SORTING
            self._set_scan(False)
            self._sort(grade)
            self._arm_to("scanning")

        self._state = STOPPED
        self.get_logger().info("demo_controller stopped.")

    def _wait_for_grade(self) -> GradeResult | None:
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            grade = self._take_grade()
            if grade is not None:
                return grade
        return None

    def _sort(self, grade: GradeResult) -> bool:
        sort_pose = f"sort_to_bin_{grade.grade.strip().lower()}"
        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {sort_pose} (hardcoded joints)."
        )

        steps = [
            ("open gripper", lambda: self._gripper_to(self._gripper_open, "open")),
            ("pick", lambda: self._arm_to("pick")),
            ("close gripper", lambda: self._gripper_to(self._gripper_close, "close")),
            ("lift", lambda: self._arm_to("lift")),
            ("sort to bin", lambda: self._arm_to(sort_pose)),
            ("open gripper", lambda: self._gripper_to(self._gripper_open, "open")),
        ]

        for label, action in steps:
            if self._stop.is_set():
                self.get_logger().warn("Stop requested mid-sort; aborting.")
                return False
            if not action():
                self.get_logger().error(f"Sort aborted at: {label}")
                return False

        self.get_logger().info(f"Sorted grade {grade.grade} into {sort_pose}.")
        return True


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = DemoController()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: (stop.set(), node._stop.set()))

    try:
        node.run()
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
