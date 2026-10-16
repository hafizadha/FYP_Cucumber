#!/usr/bin/env python3
"""sort_controller — grade -> pick/place loop for the AgroBot arm.

Motion flow is ported from the working ``waste_sorting_node`` reference:
  * MoveIt ``/move_action`` with a **PositionConstraint only** (no orientation
    constraint) on ``tcp_link`` — this is what makes KDL IK succeed on the
    physical arm.
  * gripper via ``/gripper_group_controller/follow_joint_trajectory`` driving the
    single ``right_gripper_joint`` (``left_gripper_joint`` is a URDF mimic).
  * sequence: scan -> open -> approach(hover) -> grasp -> close -> lift -> wait
    -> above bin -> release -> retreat -> scan.

State machine::

    INIT     -> wait for perception + MoveIt, move to the scan pose
    SCANNING -> scan_enable=true; wait for a fresh, valid GradeResult
    SORTING  -> scan_enable=false (latch); run the pick/place sequence
             -> SCANNING (next cucumber)

Safety: no (valid) ``GradeResult`` => no motion. A grade is only acted on when
its ``pick_xyz`` is finite/non-zero, carries no ``no_grasp`` flag, is inside the
configured workspace, and its confidence is >= ``confidence_floor``.
"""
from __future__ import annotations

import signal
import threading
import time

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import Bool

from cucumber_msgs.msg import GradeResult

from cucumber_control.moveit_interface import (
    ARM_POSES,
    BIN_CENTRES,
    BIN_TOP_Z,
    FRAME_ID,
    GRIPPER_POSES,
    MoveItInterface,
)
from cucumber_control.pose_utils import (
    actionable_grade,
    down_yaw_quaternion,
    grade_to_bin,
)

# FSM states.
INIT = "INIT"
SCANNING = "SCANNING"
SORTING = "SORTING"
STOPPED = "STOPPED"

# Latched readiness QoS (must match cucumber_perception.readiness.READY_QOS).
_READY_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)

_DEFAULT_READY_TOPICS = (
    "/cucumber/seg_node/ready,"
    "/cucumber/analysis_node/ready"
)


class SortController(Node):
    def __init__(self) -> None:
        super().__init__("sort_controller")

        # Pose / planning.
        self.declare_parameter("arm_group", "arm_group")
        self.declare_parameter("ee_link", "tcp_link")
        self.declare_parameter("scan_pose", "scanning")
        self.declare_parameter("rest_pose", "rest")
        self.declare_parameter("velocity_scaling", 1.0)
        self.declare_parameter("accel_scaling", 1.0)
        self.declare_parameter("pos_tol_m", 0.02)
        self.declare_parameter("ang_tol_rad", 0.25)
        # Position-only by default (proven on hardware). Set true to also lock
        # the gripper-down orientation.
        self.declare_parameter("constrain_orientation", False)
        self.declare_parameter("grasp_roll", 3.14159)

        # Sequence heights / offsets (m).
        self.declare_parameter("approach_height_m", 0.08)
        self.declare_parameter("lift_height_m", 0.10)
        self.declare_parameter("wait_after_lift_s", 0.5)
        self.declare_parameter("bin_hover_m", 0.10)
        self.declare_parameter("bin_release_m", 0.03)
        self.declare_parameter("retreat_height_m", 0.10)
        # Manual XY/Z correction for residual camera-mount error (hand-eye).
        self.declare_parameter("pick_offset_x", 0.0)
        self.declare_parameter("pick_offset_y", 0.0)
        self.declare_parameter("pick_offset_z", 0.0)
        # Snap the grasp height to a known tray plane (robust to depth noise).
        self.declare_parameter("use_fixed_pick_z", False)
        self.declare_parameter("pick_z_fixed", 0.21)

        # Workspace guard (base_link), applied before any motion.
        self.declare_parameter("min_x", 0.10)
        self.declare_parameter("max_x", 1.10)
        self.declare_parameter("min_y", -0.45)
        self.declare_parameter("max_y", 0.45)
        self.declare_parameter("min_z", 0.02)
        self.declare_parameter("max_z", 0.45)

        # Safety / sequence.
        self.declare_parameter("confidence_floor", 0.5)
        self.declare_parameter("wait_grade_timeout_s", 0.0)  # 0 => forever

        # Topics.
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")

        # Readiness gate: don't scan until perception reports ready.
        self.declare_parameter("wait_for_ready", True)
        self.declare_parameter("ready_topics", _DEFAULT_READY_TOPICS)
        self.declare_parameter("ready_timeout_s", 120.0)
        self.declare_parameter("ready_discovery_s", 5.0)

        # Gripper presets.
        self.declare_parameter("gripper_open", "open")
        self.declare_parameter("gripper_close_rad", 0.0)

        self._arm_group = str(self.get_parameter("arm_group").value)
        self._ee_link = str(self.get_parameter("ee_link").value)
        self._scan_pose = str(self.get_parameter("scan_pose").value)
        self._rest_pose = str(self.get_parameter("rest_pose").value)
        self._pos_tol = float(self.get_parameter("pos_tol_m").value)
        self._ang_tol = float(self.get_parameter("ang_tol_rad").value)
        self._constrain_orientation = bool(
            self.get_parameter("constrain_orientation").value
        )
        self._grasp_roll = float(self.get_parameter("grasp_roll").value)
        self._approach = float(self.get_parameter("approach_height_m").value)
        self._lift = float(self.get_parameter("lift_height_m").value)
        self._wait_after_lift = float(self.get_parameter("wait_after_lift_s").value)
        self._bin_hover = float(self.get_parameter("bin_hover_m").value)
        self._bin_release = float(self.get_parameter("bin_release_m").value)
        self._retreat = float(self.get_parameter("retreat_height_m").value)
        self._off_x = float(self.get_parameter("pick_offset_x").value)
        self._off_y = float(self.get_parameter("pick_offset_y").value)
        self._off_z = float(self.get_parameter("pick_offset_z").value)
        self._use_fixed_z = bool(self.get_parameter("use_fixed_pick_z").value)
        self._pick_z_fixed = float(self.get_parameter("pick_z_fixed").value)
        self._min_x = float(self.get_parameter("min_x").value)
        self._max_x = float(self.get_parameter("max_x").value)
        self._min_y = float(self.get_parameter("min_y").value)
        self._max_y = float(self.get_parameter("max_y").value)
        self._min_z = float(self.get_parameter("min_z").value)
        self._max_z = float(self.get_parameter("max_z").value)
        self._conf_floor = float(self.get_parameter("confidence_floor").value)
        self._wait_timeout = float(self.get_parameter("wait_grade_timeout_s").value)
        self._grade_topic = str(self.get_parameter("grade_topic").value)
        self._scan_enable_topic = str(self.get_parameter("scan_enable_topic").value)
        self._wait_for_ready_enabled = bool(
            self.get_parameter("wait_for_ready").value
        )
        self._ready_topics = [
            t.strip()
            for t in str(self.get_parameter("ready_topics").value).split(",")
            if t.strip()
        ]
        self._ready_timeout = float(self.get_parameter("ready_timeout_s").value)
        self._ready_discovery = float(self.get_parameter("ready_discovery_s").value)
        self._gripper_open = str(self.get_parameter("gripper_open").value)
        self._gripper_close = float(self.get_parameter("gripper_close_rad").value)

        self._iface = MoveItInterface(
            self,
            arm_group=self._arm_group,
            ee_link=self._ee_link,
            velocity_scaling=float(self.get_parameter("velocity_scaling").value),
            accel_scaling=float(self.get_parameter("accel_scaling").value),
        )

        self._scan_pub = self.create_publisher(Bool, self._scan_enable_topic, 10)
        self._grade: GradeResult | None = None
        self.create_subscription(GradeResult, self._grade_topic, self._on_grade, 10)

        # Readiness gate state.
        self._ready_seen: set[str] = set()
        self._ready_sub_topics: set[str] = set()
        self._ready_subs = []

        self._state = INIT
        self._stop = threading.Event()

    # ── readiness gate ────────────────────────────────────────────────────────

    def _on_ready(self, topic: str, msg: Bool) -> None:
        if msg.data and topic not in self._ready_seen:
            self._ready_seen.add(topic)
            self.get_logger().info(
                f"ready: {topic} ({len(self._ready_seen)} received)"
            )

    def _subscribe_ready(self, topic: str) -> None:
        if topic in self._ready_sub_topics:
            return
        self._ready_sub_topics.add(topic)
        self._ready_subs.append(
            self.create_subscription(
                Bool, topic, lambda msg, t=topic: self._on_ready(t, msg), _READY_QOS
            )
        )

    def _wait_for_ready(self) -> bool:
        """Wait for the perception nodes to report ready (or timeout)."""
        if not self._wait_for_ready_enabled or not self._ready_topics:
            return True

        deadline = time.monotonic() + max(0.0, self._ready_discovery)
        while rclpy.ok() and not self._stop.is_set():
            for topic in self._ready_topics:
                if self.count_publishers(topic) > 0:
                    self._subscribe_ready(topic)
            if self._ready_sub_topics and self._ready_sub_topics.issubset(
                self._ready_seen
            ):
                break
            if time.monotonic() >= deadline:
                break
            rclpy.spin_once(self, timeout_sec=0.1)

        expected = set(self._ready_sub_topics)
        if not expected:
            self.get_logger().warn(
                "no perception readiness publishers found; proceeding to scan."
            )
            return True

        self.get_logger().info(f"waiting for perception ready: {sorted(expected - self._ready_seen)}")
        deadline = time.monotonic() + max(0.0, self._ready_timeout)
        while rclpy.ok() and not self._stop.is_set():
            remaining = expected - self._ready_seen
            if not remaining:
                self.get_logger().info("all perception nodes ready.")
                return True
            if time.monotonic() >= deadline:
                self.get_logger().warn(
                    f"readiness timeout; missing {sorted(remaining)} — proceeding."
                )
                return False
            rclpy.spin_once(self, timeout_sec=0.1)
        return False

    # ── inputs ────────────────────────────────────────────────────────────────

    def _on_grade(self, msg: GradeResult) -> None:
        self._grade = msg

    def _set_scan(self, enabled: bool) -> None:
        msg = Bool()
        msg.data = bool(enabled)
        self._scan_pub.publish(msg)
        self.get_logger().info(f"scan_enable = {enabled}")

    def _take_grade(self) -> GradeResult | None:
        """Return the pending grade iff it is a valid, actionable grasp."""
        msg = self._grade
        if msg is None:
            return None
        self._grade = None
        p = msg.pick_xyz
        ok, reason = actionable_grade(
            msg.grade, float(msg.confidence), msg.flags,
            p.x, p.y, p.z, self._conf_floor,
        )
        if not ok:
            self.get_logger().warn(f"Ignoring grade ({reason}); not moving.")
            return None
        return msg

    def _wait_for_grade(self) -> GradeResult | None:
        deadline = (
            time.monotonic() + self._wait_timeout
            if self._wait_timeout > 0.0
            else None
        )
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            grade = self._take_grade()
            if grade is not None:
                return grade
            if deadline is not None and time.monotonic() > deadline:
                self.get_logger().warn("Timed out waiting for a grade.")
                return None
        return None

    # ── pose helpers ──────────────────────────────────────────────────────────

    def _pose(self, x: float, y: float, z: float, yaw: float) -> PoseStamped:
        p = PoseStamped()
        p.header.frame_id = FRAME_ID
        p.pose.position.x = float(x)
        p.pose.position.y = float(y)
        p.pose.position.z = float(z)
        qx, qy, qz, qw = down_yaw_quaternion(yaw, self._grasp_roll)
        p.pose.orientation.x = qx
        p.pose.orientation.y = qy
        p.pose.orientation.z = qz
        p.pose.orientation.w = qw
        return p

    def _go(self, x, y, z, yaw, label: str) -> bool:
        self.get_logger().info(f"── {label} ── ({x:.3f}, {y:.3f}, {z:.3f})")
        return self._iface.plan_to_pose(
            self._pose(x, y, z, yaw),
            pos_tol=self._pos_tol,
            ang_tol=self._ang_tol,
            constrain_orientation=self._constrain_orientation,
        )

    def _arm_to(self, name: str) -> bool:
        return self._iface.arm_to(name)

    def _gripper(self, positions) -> bool:
        return self._iface.gripper_to(positions)

    def _in_workspace(self, x, y, z) -> bool:
        return (
            self._min_x <= x <= self._max_x
            and self._min_y <= y <= self._max_y
            and self._min_z <= z <= self._max_z
        )

    def _sleep(self, duration: float) -> None:
        end = time.monotonic() + max(0.0, duration)
        while rclpy.ok() and not self._stop.is_set():
            remaining = end - time.monotonic()
            if remaining <= 0.0:
                break
            rclpy.spin_once(self, timeout_sec=min(0.05, remaining))

    # ── FSM ───────────────────────────────────────────────────────────────────

    def run(self) -> None:
        if not self._iface.wait_for_servers(require_gripper=True):
            self.get_logger().error("MoveIt/gripper servers unavailable; idle.")
            return

        self._wait_for_ready()
        if self._stop.is_set() or not rclpy.ok():
            self._state = STOPPED
            return

        self.get_logger().info(f"INIT: moving to scan pose '{self._scan_pose}'")
        if not self._arm_to(self._scan_pose):
            self.get_logger().warn(
                f"Could not reach '{self._scan_pose}'; continuing anyway."
            )
        self._gripper(GRIPPER_POSES[self._gripper_open])

        while rclpy.ok() and not self._stop.is_set():
            self._state = SCANNING
            self._set_scan(True)
            grade = self._wait_for_grade()
            if grade is None:
                break

            self._state = SORTING
            self._set_scan(False)
            self._sort(grade)

            self._arm_to(self._scan_pose)

        self._state = STOPPED
        self.get_logger().info("sort_controller stopped.")

    def _sort(self, grade: GradeResult) -> bool:
        bin_id = grade_to_bin(grade.grade)
        if bin_id is None:
            self.get_logger().warn(f"No bin for grade '{grade.grade}'; skipping.")
            return False

        p = grade.pick_xyz
        x = float(p.x) + self._off_x
        y = float(p.y) + self._off_y
        if self._use_fixed_z:
            z = self._pick_z_fixed
        else:
            z = float(p.z) + self._off_z
        yaw = float(grade.pick_angle_rad)

        if not self._in_workspace(x, y, z):
            self.get_logger().warn(
                f"Pick target out of workspace ({x:.3f},{y:.3f},{z:.3f}); "
                f"x[{self._min_x},{self._max_x}] y[{self._min_y},{self._max_y}] "
                f"z[{self._min_z},{self._max_z}]. Not moving."
            )
            return False

        bx, by = BIN_CENTRES[bin_id]
        bin_hover_z = BIN_TOP_Z + self._bin_hover
        bin_release_z = BIN_TOP_Z + self._bin_release
        retreat_z = BIN_TOP_Z + self._retreat

        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {bin_id}: "
            f"pick=({x:.3f},{y:.3f},{z:.3f}) yaw={yaw:.2f} rad"
        )

        steps = [
            ("open gripper",
             lambda: self._gripper(GRIPPER_POSES[self._gripper_open])),
            ("approach",
             lambda: self._go(x, y, z + self._approach, yaw, "approach")),
            ("grasp",
             lambda: self._go(x, y, z, yaw, "grasp")),
            ("close gripper",
             lambda: self._gripper([self._gripper_close])),
            ("lift",
             lambda: self._go(x, y, z + self._lift, yaw, "lift")),
            ("wait after lift",
             lambda: (self._sleep(self._wait_after_lift) or True)),
            ("above bin hover",
             lambda: self._go(bx, by, bin_hover_z, yaw, f"above {bin_id}")),
            ("place",
             lambda: self._go(bx, by, bin_release_z, yaw, f"place {bin_id}")),
            ("open gripper",
             lambda: self._gripper(GRIPPER_POSES[self._gripper_open])),
            ("retreat",
             lambda: self._go(bx, by, retreat_z, yaw, "retreat")),
        ]

        for label, action in steps:
            if self._stop.is_set():
                self.get_logger().warn("Stop requested mid-sort; aborting.")
                return False
            if not action():
                self.get_logger().error(f"Sort aborted at: {label}")
                return False

        self.get_logger().info(f"✓ Sorted grade {grade.grade} into {bin_id}.")
        return True

    def go_rest(self) -> None:
        """Best-effort return to the rest pose (called on shutdown)."""
        if self._rest_pose in ARM_POSES:
            self.get_logger().info(f"shutdown: returning to '{self._rest_pose}'")
            self._gripper(GRIPPER_POSES["close"])
            self._arm_to(self._rest_pose)


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = SortController()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: (stop.set(), node._stop.set()))

    try:
        node.run()
    finally:
        try:
            if rclpy.ok():
                node.go_rest()
        except Exception:  # noqa: BLE001
            pass
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
