#!/usr/bin/env python3
"""demo_controller — owns the grade -> sort loop.

State machine::

    INIT     -> wait MoveIt/JTC, home arm + set gripper, move to scan pose
    SCANNING -> scan_enable=true; wait for a fresh, valid GradeResult
    SORTING  -> scan_enable=false (latch); pre_grasp -> grasp -> close ->
                lift -> sort_to_bin(grade) -> open -> return scan pose
             -> SCANNING (next cucumber)
    STOP     -> stop sorting, close gripper, return to rest

Safety: no (valid) ``GradeResult`` => no motion. A grade is only acted on when
its ``pick_xyz`` is non-zero/finite, it carries no ``no_grasp`` flag, and its
confidence is >= ``confidence_floor``. Perception is latched off during SORTING
so the arm's own motion and the same cucumber are not re-detected.

The node runs the FSM in a blocking ``run()`` loop: it must not be added to an
external executor.
"""
from __future__ import annotations

import math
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
    FRAME_ID, ARM_JOINTS, ARM_POSES, GRIPPER_POSES,
    MoveItInterface,
)
from cucumber_control.pose_utils import (
    actionable_grade,
    clamp_z,
    rpy_to_quaternion,
)

# Original precise homing positions; sorting keeps its calibrated joint targets.
HOME_POSES = {
    "rest": [0.0] * 6,
    "detect": ARM_POSES["detect"],
    "scanning": [math.radians(d) for d in (0, 62, -69, -65, 0, 0)],
}

# FSM states.
INIT = "INIT"
SCANNING = "SCANNING"
SORTING = "SORTING"
STOPPED = "STOPPED"


class DemoController(Node):
    def __init__(self) -> None:
        super().__init__("demo_controller")

        # Startup / shutdown. Sorting can be disabled without disabling homing.
        self._with_sort = bool(self.declare_parameter("with_sort", True).value)
        self._scan_pose = str(self.declare_parameter("scan_pose", "scanning").value)
        self._start_pose = str(self.declare_parameter("start_pose", self._scan_pose).value)
        self._stop_pose = str(self.declare_parameter("stop_pose", "rest").value)
        self._start_gripper = str(self.declare_parameter("start_gripper", "partial_open").value)
        self._stop_gripper = str(self.declare_parameter("stop_gripper", "close").value)
        self._stop_dur = float(self.declare_parameter("stop_duration", 2.0).value)
        self._grip_dur = float(self.declare_parameter("gripper_duration", 1.5).value)
        self._at_start = False
        self._stop = threading.Event()

        # Pose / planning.
        self.declare_parameter("arm_group", "arm_group")
        self.declare_parameter("ee_link", "tcp_link")
        self.declare_parameter("velocity_scaling", 0.3)
        self.declare_parameter("accel_scaling", 0.3)
        self.declare_parameter("pos_tol_m", 0.01)
        self.declare_parameter("ang_tol_rad", 0.1)
        self.declare_parameter("constrain_orientation", True)
        # Orient the TCP toward the tray with fixed yaw in base_link.
        self.declare_parameter("grasp_roll", math.pi / 2)
        self.declare_parameter("grasp_pitch", math.pi / 2)
        # Sequence heights / offsets (m).
        self.declare_parameter("approach_height_m", 0.08)
        self.declare_parameter("lift_height_m", 0.10)
        self.declare_parameter("grasp_depth_offset_m", 0.0)
        self.declare_parameter("pick_z_offset_m", 0.0)
        # Clamp a noisy pick height to the tray plane.
        self.declare_parameter("tray_z", 0.0)
        self.declare_parameter("tray_z_tol_m", 0.03)

        # Safety / sequence.
        self.declare_parameter("confidence_floor", 0.5)
        self.declare_parameter("wait_grade_timeout_s", 0.0)  # 0 => forever

        # Topics.
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")
        # Startup gate: wait until the whole stack is up before INIT.
        self.declare_parameter("ready_topic", "/cucumber/system_ready")
        self.declare_parameter("wait_for_ready", True)
        self.declare_parameter("ready_timeout_s", 300.0)
        self.declare_parameter("ready_grace_s", 10.0)

        # Gripper presets. Open is a named state; the grasp closure is an
        # explicit finger angle (0.0 fully closed .. 0.7 fully open) so it can
        # be tuned to the cucumber diameter without a name collision.
        self.declare_parameter("gripper_open", "open")
        self.declare_parameter("gripper_close_rad", 0.3)

        self._arm_group = str(self.get_parameter("arm_group").value)
        self._ee_link = str(self.get_parameter("ee_link").value)
        self._pos_tol = float(self.get_parameter("pos_tol_m").value)
        self._ang_tol = float(self.get_parameter("ang_tol_rad").value)
        self._constrain_orientation = bool(
            self.get_parameter("constrain_orientation").value
        )
        self._grasp_roll = float(self.get_parameter("grasp_roll").value)
        self._grasp_pitch = float(self.get_parameter("grasp_pitch").value)
        self._approach = float(self.get_parameter("approach_height_m").value)
        self._lift = float(self.get_parameter("lift_height_m").value)
        self._grasp_offset = float(self.get_parameter("grasp_depth_offset_m").value)
        self._pick_z_offset = float(self.get_parameter("pick_z_offset_m").value)
        if not math.isfinite(self._pick_z_offset):
            raise ValueError("pick_z_offset_m must be finite")
        self._tray_z = float(self.get_parameter("tray_z").value)
        self._tray_z_tol = float(self.get_parameter("tray_z_tol_m").value)
        self._conf_floor = float(self.get_parameter("confidence_floor").value)
        self._wait_timeout = float(self.get_parameter("wait_grade_timeout_s").value)
        self._grade_topic = str(self.get_parameter("grade_topic").value)
        self._scan_enable_topic = str(self.get_parameter("scan_enable_topic").value)
        self._ready_topic = str(self.get_parameter("ready_topic").value)
        self._wait_for_ready = bool(self.get_parameter("wait_for_ready").value)
        self._ready_timeout = float(self.get_parameter("ready_timeout_s").value)
        self._ready_grace = float(self.get_parameter("ready_grace_s").value)
        self._gripper_open = str(self.get_parameter("gripper_open").value)
        self._gripper_close_rad = float(
            self.get_parameter("gripper_close_rad").value
        )

        self._iface = MoveItInterface(
            self,
            arm_group=self._arm_group,
            ee_link=self._ee_link,
            velocity_scaling=float(self.get_parameter("velocity_scaling").value),
            accel_scaling=float(self.get_parameter("accel_scaling").value),
            stop_event=self._stop,
        )

        self._scan_pub = self.create_publisher(Bool, self._scan_enable_topic, 10)
        self._grade: GradeResult | None = None
        self._grade_sub = self.create_subscription(
            GradeResult, self._grade_topic, self._on_grade, 10
        )
        self._state = INIT

        # Latched startup gate (system_ready).
        self._ready = False
        self._ready_sub = self.create_subscription(
            Bool, self._ready_topic, self._on_ready, self._ready_qos()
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

    def _wait_ready(self) -> bool:
        """Block until /cucumber/system_ready flips true (or timeout/stop)."""
        if not self._wait_for_ready:
            return True
        self.get_logger().info(
            f"Waiting for the stack to be READY on '{self._ready_topic}' ..."
        )
        deadline = time.monotonic() + self._ready_timeout
        last = 0.0
        no_pub_since = None
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            now = time.monotonic()
            if self._ready:
                self.get_logger().info("System READY; starting the sort FSM.")
                return True
            # Standalone fallback: no coordinator -> don't block forever; the
            # subsequent wait_for_servers() will gate on MoveIt directly.
            if self.count_publishers(self._ready_topic) == 0:
                if no_pub_since is None:
                    no_pub_since = now
                elif now - no_pub_since >= self._ready_grace:
                    self.get_logger().warn(
                        f"no publisher on '{self._ready_topic}'; proceeding "
                        "ungated (waiting for MoveIt directly)."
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
                    f"system_ready not received within "
                    f"{self._ready_timeout:.0f}s."
                )
                return False
        return False

    # Inputs

    def _on_grade(self, msg: GradeResult) -> None:
        self._grade = msg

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

    def set_scan(self, enabled: bool) -> None:
        msg = Bool()
        msg.data = bool(enabled)
        self._scan_pub.publish(msg)
        self.get_logger().info(f"scan_enable = {enabled}")



    # Pose helpers

    def _pose(self, x: float, y: float, z: float) -> PoseStamped:
        p = PoseStamped()
        p.header.frame_id = FRAME_ID
        p.pose.position.x = float(x)
        p.pose.position.y = float(y)
        p.pose.position.z = float(z)
        # Cucumbers are placed along the same tray direction for each pickup.
        qx, qy, qz, qw = rpy_to_quaternion(self._grasp_roll, self._grasp_pitch, 0.0)
        p.pose.orientation.x = qx
        p.pose.orientation.y = qy
        p.pose.orientation.z = qz
        p.pose.orientation.w = qw
        return p

    def _go(self, x, y, z, label: str) -> bool:
        self.get_logger().info(f"── {label} ──")
        return self._iface.plan_to_pose(
            self._pose(x, y, z),
            pos_tol=self._pos_tol,
            ang_tol=self._ang_tol,
            constrain_orientation=self._constrain_orientation,
        )

    # FSM

    def run(self) -> None:
        if not self._wait_ready() or self._stop.is_set():
            self.get_logger().error("System not ready; demo_controller idle.")
            return
        if not self._iface.wait_for_servers():
            self.get_logger().error("Servers unavailable; demo_controller idle.")
            return
        if self._start_pose not in HOME_POSES or self._stop_pose not in HOME_POSES:
            self.get_logger().error("Unknown start/stop pose; not moving.")
            return
        if self._start_gripper not in GRIPPER_POSES or self._stop_gripper not in GRIPPER_POSES:
            self.get_logger().error("Unknown start/stop gripper state; not moving.")
            return
        if self._with_sort and self._scan_pose not in ARM_POSES:
            self.get_logger().error("Unknown scan pose; not moving.")
            return

        if self._with_sort:
            self.set_scan(False)
        self.get_logger().info(f"INIT: homing to '{self._start_pose}'")
        self._at_start = self._iface.plan_to_joints(
            ARM_JOINTS, HOME_POSES[self._start_pose], group="arm_group", timeout=120.0,
        )
        if not self._at_start or self._stop.is_set():
            return
        if not self._iface.home_gripper(self._start_gripper, self._grip_dur):
            return

        if self._with_sort and not self._stop.is_set():
            if not self._iface.arm_to(self._scan_pose):
                self.get_logger().error("Could not reach scan pose; sorting disabled.")
            else:
                # Ignore any grade queued before startup/homing finished.
                self._grade = None
                while rclpy.ok() and not self._stop.is_set():
                    self._state = SCANNING
                    self.set_scan(True)
                    grade = self._wait_for_grade()
                    if grade is None:
                        break
                    self._state = SORTING
                    self.set_scan(False)
                    self.sort(grade)
                    if self._stop.is_set() or not self._iface.motion_settled:
                        break
                    if not self._iface.arm_to(self._scan_pose):
                        self.get_logger().error("Could not return to scan pose; sorting stopped.")
                        break

        # Vision-only mode and grade-timeout mode still keep the arm homed.
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)

    def shutdown_arm(self) -> bool:
        self._state = STOPPED
        if not self._at_start or not rclpy.ok():
            return True
        if self._with_sort:
            self.set_scan(False)
        if not self._iface.motion_settled:
            self.get_logger().error("Motion state unknown; skipping return-to-rest.")
            return False
        self.get_logger().info(f"Shutdown: closing gripper and returning to '{self._stop_pose}'")
        self._iface.home_gripper(self._stop_gripper, self._grip_dur, cleanup=True)
        if not self._iface.motion_settled:
            return False
        return self._iface.return_to_rest(HOME_POSES[self._stop_pose], self._stop_dur)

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

    def sort(self, grade: GradeResult) -> bool:
        p = grade.pick_xyz
        x, y = float(p.x), float(p.y)
        z = clamp_z(float(p.z), self._tray_z, self._tray_z_tol) + self._pick_z_offset
        sort_pose = f"sort_to_bin_{grade.grade.strip().lower()}"

        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {sort_pose}: pick=({x:.3f},{y:.3f},{z:.3f})"
            f" fixed yaw=0 rad, Z offset={self._pick_z_offset:+.3f} m"
        )

        steps = [
            ("open gripper", lambda: self._iface.gripper(self._gripper_open)),
            ("pre-grasp", lambda: self._go(x, y, z + self._approach, "pre-grasp")),
            ("grasp", lambda: self._go(x, y, z + self._grasp_offset, "grasp")),
            (
                "close gripper",
                lambda: self._iface.gripper_to([self._gripper_close_rad]),
            ),
            ("lift", lambda: self._go(x, y, z + self._lift, "lift")),
            (
                f"sort to {sort_pose}",
                lambda: self._iface.arm_to(sort_pose),
            ),
            ("open gripper", lambda: self._iface.gripper(self._gripper_open)),
        ]

        for label, action in steps:
            if self._stop.is_set():
                self.get_logger().warn("Stop requested mid-sort; aborting.")
                return False
            if not action():
                self.get_logger().error(f"Sort aborted at: {label}")
                return False

        self.get_logger().info(f"✓ Sorted grade {grade.grade} into {sort_pose}.")
        return True


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = DemoController()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: node._stop.set())

    try:
        node.run()
    finally:
        try:
            if not node.shutdown_arm():
                node.get_logger().error("Return-to-rest failed; check the arm before restarting.")
        finally:
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == "__main__":
    main()
