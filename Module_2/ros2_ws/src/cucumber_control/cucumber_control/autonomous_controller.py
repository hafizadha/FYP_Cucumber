#!/usr/bin/env python3
"""autonomous_controller — scanning -> IK-grasp -> sort loop (viva demo).

Autonomous version of ``demo_controller``: instead of a hardcoded pick pose it
computes the pick joints from the cucumber's 3D position using the *simple*
numeric IK in ``arm_ik`` (no MoveIt / planning / collision checking).

Flow::

    INIT    -> wait /cucumber/system_ready + JTC servers -> move to `scanning`
    SCANNING-> scan_enable=true; wait for a valid GradeResult (A/B/C, conf>=floor,
               pick_xyz finite & non-zero, no `no_grasp` flag)
    SORTING -> scan_enable=false; open -> pre-grasp (IK to pick_xyz + approach)
               -> grasp (IK to pick_xyz) -> close -> sort_to_bin_<grade> -> open
             -> SCANNING (next cucumber)

The arm is driven directly to the ros2_control FollowJointTrajectory servers.
``pick_xyz`` is produced by the perception depth node (needs ``run_depth:=true``)
and attached to ``GradeResult`` by the analysis node.
"""
from __future__ import annotations

import signal
import threading
import time

import builtin_interfaces.msg
import numpy as np
import rclpy
from control_msgs.action import FollowJointTrajectory
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import Bool
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from cucumber_msgs.msg import GradeResult

from cucumber_control import arm_ik
from cucumber_control.pose_utils import actionable_grade

# FSM states.
INIT = "INIT"
SCANNING = "SCANNING"
SORTING = "SORTING"
STOPPED = "STOPPED"

GRIPPER_JOINTS = ["right_gripper_joint"]


class AutonomousController(Node):
    def __init__(self) -> None:
        super().__init__("autonomous_controller")

        self.declare_parameter("scanning_pose", arm_ik.SCANNING_POSE.tolist())
        self.declare_parameter("sort_to_bin_a", [0.0] * 6)
        self.declare_parameter("sort_to_bin_b", [0.0] * 6)
        self.declare_parameter("sort_to_bin_c", [0.0] * 6)
        self.declare_parameter("gripper_open", 0.7)
        self.declare_parameter("gripper_close", 0.0)
        self.declare_parameter("arm_move_duration_s", 2.0)
        self.declare_parameter("gripper_move_duration_s", 1.5)
        # Height above pick_xyz to approach from before grasping.
        self.declare_parameter("approach_offset_z", 0.06)
        # Fixed wrist joints for the IK (gripper roll/yaw).
        self.declare_parameter("ik_fixed_joint_5", 0.0)
        self.declare_parameter("ik_fixed_joint_6", 0.0)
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

        self._scan = _pose("scanning_pose")
        self._poses = {
            "sort_to_bin_a": _pose("sort_to_bin_a"),
            "sort_to_bin_b": _pose("sort_to_bin_b"),
            "sort_to_bin_c": _pose("sort_to_bin_c"),
        }
        self._gripper_open = float(self.get_parameter("gripper_open").value)
        self._gripper_close = float(self.get_parameter("gripper_close").value)
        self._arm_dur = float(self.get_parameter("arm_move_duration_s").value)
        self._grip_dur = float(self.get_parameter("gripper_move_duration_s").value)
        self._approach_z = float(self.get_parameter("approach_offset_z").value)
        self._ik_fixed = {
            4: float(self.get_parameter("ik_fixed_joint_5").value),
            5: float(self.get_parameter("ik_fixed_joint_6").value),
        }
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
            "autonomous_controller ready (scanning -> IK grasp -> sort; direct JTC)."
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
                self.get_logger().info("System READY; starting the autonomous FSM.")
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

    def _arm_to_joints(self, joints: list[float], label: str) -> bool:
        return self._move_joints(
            self._arm_client, arm_ik.ARM_JOINT_NAMES, joints, self._arm_dur, label
        )

    def _arm_to(self, pose: str) -> bool:
        if pose == "scanning":
            return self._arm_to_joints(self._scan, "scanning")
        if pose not in self._poses:
            self.get_logger().error(f"Unknown pose '{pose}'.")
            return False
        self.get_logger().info(f"── arm -> {pose} ──")
        return self._arm_to_joints(self._poses[pose], pose)

    def _gripper_to(self, value: float, label: str) -> bool:
        return self._move_joints(
            self._gripper_client, GRIPPER_JOINTS, [value], self._grip_dur, label
        )

    def _set_scan(self, enabled: bool) -> None:
        msg = Bool()
        msg.data = bool(enabled)
        self._scan_pub.publish(msg)
        self.get_logger().info(f"scan_enable = {enabled}")

    # ── IK ────────────────────────────────────────────────────────────────────

    def _ik_joints(self, x: float, y: float, z: float) -> list[float] | None:
        target = np.array([x, y, z], dtype=float)
        angles, ok = arm_ik.solve_ik(target, seed=self._scan, fixed=self._ik_fixed)
        if not ok:
            self.get_logger().error(
                f"IK did not converge for target ({x:.3f}, {y:.3f}, {z:.3f})."
            )
            return None
        return [float(a) for a in angles]

    # ── grade gate ────────────────────────────────────────────────────────────

    def _take_grade(self) -> GradeResult | None:
        msg = self._grade
        self._grade = None
        if msg is None:
            return None
        p = msg.pick_xyz
        ok, reason = actionable_grade(
            msg.grade, float(msg.confidence), msg.flags,
            p.x, p.y, p.z, self._conf_floor,
        )
        if not ok:
            self.get_logger().warn(f"Ignoring grade ({reason}); not moving.")
            return None
        return msg

    # ── FSM ───────────────────────────────────────────────────────────────────

    def run(self) -> None:
        if not self._wait_ready():
            self.get_logger().error("System not ready; autonomous_controller idle.")
            return
        if not self._arm_client.wait_for_server(timeout_sec=120.0):
            self.get_logger().error("Arm JTC server unavailable; idle.")
            return
        if not self._gripper_client.wait_for_server(timeout_sec=120.0):
            self.get_logger().error("Gripper JTC server unavailable; idle.")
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
        self.get_logger().info("autonomous_controller stopped.")

    def _wait_for_grade(self) -> GradeResult | None:
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            grade = self._take_grade()
            if grade is not None:
                return grade
        return None

    def _sort(self, grade: GradeResult) -> bool:
        p = grade.pick_xyz
        x, y, z = float(p.x), float(p.y), float(p.z)
        sort_pose = f"sort_to_bin_{grade.grade.strip().lower()}"

        pre = self._ik_joints(x, y, z + self._approach_z)
        pick = self._ik_joints(x, y, z)
        if pre is None or pick is None:
            self.get_logger().error("IK failed; skipping this sort cycle.")
            return False

        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {sort_pose}: "
            f"pick=({x:.3f},{y:.3f},{z:.3f}) (IK, direct JTC)."
        )

        steps = [
            ("open gripper", lambda: self._gripper_to(self._gripper_open, "open")),
            ("pre-grasp", lambda: self._arm_to_joints(pre, "pre-grasp")),
            ("grasp", lambda: self._arm_to_joints(pick, "grasp")),
            ("close gripper", lambda: self._gripper_to(self._gripper_close, "close")),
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
    node = AutonomousController()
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
