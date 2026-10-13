#!/usr/bin/env python3
"""sort_controller — owns the grade -> sort loop (PLAN.md Week 3).

State machine::

    INIT     -> wait MoveIt/JTC, move to the scan pose (arm_home's "scanning"),
                publish scene
    SCANNING -> scan_enable=true; wait for a fresh, valid GradeResult
    SORTING  -> scan_enable=false (latch); pre_grasp -> grasp -> close ->
                lift -> above_bin(grade) -> open -> return scan pose
             -> SCANNING (next cucumber)

Safety: no (valid) ``GradeResult`` => no motion. A grade is only acted on when
its ``pick_xyz`` is non-zero/finite, it carries no ``no_grasp`` flag, and its
confidence is >= ``confidence_floor``. Perception is latched off during SORTING
so the arm's own motion and the same cucumber are not re-detected.

The node runs the FSM in a blocking ``run()`` loop (like ``agrobot_scene``'s
``pick_place``): it must not be added to an external executor.
"""
from __future__ import annotations

import signal
import threading
import time

import rclpy
from geometry_msgs.msg import PoseStamped
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from std_msgs.msg import Bool

from cucumber_msgs.msg import GradeResult

from cucumber_control.moveit_interface import (
    BIN_CENTRES,
    BIN_TOP_Z,
    FRAME_ID,
    MoveItInterface,
)
from cucumber_control.pose_utils import (
    actionable_grade,
    clamp_z,
    down_yaw_quaternion,
    grade_to_bin,
)

# FSM states.
INIT = "INIT"
SCANNING = "SCANNING"
SORTING = "SORTING"
STOPPED = "STOPPED"


class SortController(Node):
    def __init__(self) -> None:
        super().__init__("sort_controller")

        # Pose / planning.
        self.declare_parameter("arm_group", "arm_group")
        self.declare_parameter("ee_link", "tcp_link")
        # Pose the arm holds while scanning for a cucumber. This is the same
        # pose arm_home uses at startup (camera pointed at the tray).
        self.declare_parameter("scan_pose", "scanning")
        self.declare_parameter("velocity_scaling", 0.3)
        self.declare_parameter("accel_scaling", 0.3)
        self.declare_parameter("pos_tol_m", 0.01)
        self.declare_parameter("ang_tol_rad", 0.1)
        self.declare_parameter("constrain_orientation", True)
        # Gripper-down orientation base roll (pi) and approach yaw source.
        self.declare_parameter("grasp_roll", 3.14159)
        # Sequence heights / offsets (m).
        self.declare_parameter("approach_height_m", 0.08)
        self.declare_parameter("lift_height_m", 0.10)
        self.declare_parameter("grasp_depth_offset_m", 0.0)
        self.declare_parameter("drop_clearance_m", 0.08)
        # Clamp a noisy pick height to the tray plane.
        self.declare_parameter("tray_z", 0.0)
        self.declare_parameter("tray_z_tol_m", 0.03)

        # Safety / sequence.
        self.declare_parameter("confidence_floor", 0.5)
        self.declare_parameter("publish_scene", True)
        self.declare_parameter("wait_grade_timeout_s", 0.0)  # 0 => forever

        # Topics.
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")

        # Gripper presets. Open is a named state; the grasp closure is an
        # explicit finger angle (0.0 fully closed .. 0.7 fully open) so it can
        # be tuned to the cucumber diameter without a name collision.
        self.declare_parameter("gripper_open", "open")
        self.declare_parameter("gripper_close_rad", 0.3)

        self._arm_group = str(self.get_parameter("arm_group").value)
        self._ee_link = str(self.get_parameter("ee_link").value)
        self._scan_pose = str(self.get_parameter("scan_pose").value)
        self._pos_tol = float(self.get_parameter("pos_tol_m").value)
        self._ang_tol = float(self.get_parameter("ang_tol_rad").value)
        self._constrain_orientation = bool(
            self.get_parameter("constrain_orientation").value
        )
        self._grasp_roll = float(self.get_parameter("grasp_roll").value)
        self._approach = float(self.get_parameter("approach_height_m").value)
        self._lift = float(self.get_parameter("lift_height_m").value)
        self._grasp_offset = float(self.get_parameter("grasp_depth_offset_m").value)
        self._drop_clearance = float(self.get_parameter("drop_clearance_m").value)
        self._tray_z = float(self.get_parameter("tray_z").value)
        self._tray_z_tol = float(self.get_parameter("tray_z_tol_m").value)
        self._conf_floor = float(self.get_parameter("confidence_floor").value)
        self._publish_scene = bool(self.get_parameter("publish_scene").value)
        self._wait_timeout = float(self.get_parameter("wait_grade_timeout_s").value)
        self._grade_topic = str(self.get_parameter("grade_topic").value)
        self._scan_enable_topic = str(self.get_parameter("scan_enable_topic").value)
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
        )

        self._scan_pub = self.create_publisher(Bool, self._scan_enable_topic, 10)
        self._grade: GradeResult | None = None
        self._grade_t = 0.0
        self._grade_sub = self.create_subscription(
            GradeResult, self._grade_topic, self._on_grade, 10
        )
        self._state = INIT
        self._stop = threading.Event()

    # ── inputs ────────────────────────────────────────────────────────────────

    def _on_grade(self, msg: GradeResult) -> None:
        self._grade = msg
        self._grade_t = time.monotonic()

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

    def _set_scan(self, enabled: bool) -> None:
        msg = Bool()
        msg.data = bool(enabled)
        self._scan_pub.publish(msg)
        self.get_logger().info(f"scan_enable = {enabled}")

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
        self.get_logger().info(f"── {label} ──")
        return self._iface.plan_to_pose(
            self._pose(x, y, z, yaw),
            pos_tol=self._pos_tol,
            ang_tol=self._ang_tol,
            constrain_orientation=self._constrain_orientation,
        )

    # ── FSM ───────────────────────────────────────────────────────────────────

    def run(self) -> None:
        if not self._iface.wait_for_servers():
            self.get_logger().error("Servers unavailable; sort_controller idle.")
            return

        self.get_logger().info(f"INIT: moving to scan pose '{self._scan_pose}'")
        if not self._iface.arm_to(self._scan_pose):
            self.get_logger().warn(
                f"Could not reach '{self._scan_pose}'; continuing anyway."
            )
        if self._publish_scene:
            self._iface.publish_scene()

        while rclpy.ok() and not self._stop.is_set():
            self._state = SCANNING
            self._set_scan(True)
            grade = self._wait_for_grade()
            if grade is None:
                break
            self._state = SORTING
            self._set_scan(False)
            self._sort(grade)
            # Return to the scan pose for the next cucumber.
            self._iface.arm_to(self._scan_pose)

        self._state = STOPPED
        self.get_logger().info("sort_controller stopped.")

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

    def _sort(self, grade: GradeResult) -> bool:
        bin_id = grade_to_bin(grade.grade)
        p = grade.pick_xyz
        x, y = float(p.x), float(p.y)
        z = clamp_z(float(p.z), self._tray_z, self._tray_z_tol)
        yaw = float(grade.pick_angle_rad)
        bx, by = BIN_CENTRES[bin_id]
        drop_z = BIN_TOP_Z + self._drop_clearance

        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {bin_id}: pick=({x:.3f},{y:.3f},{z:.3f})"
            f" yaw={yaw:.2f} rad"
        )

        steps = [
            ("open gripper", lambda: self._iface.gripper(self._gripper_open)),
            ("pre-grasp", lambda: self._go(x, y, z + self._approach, yaw, "pre-grasp")),
            ("grasp", lambda: self._go(x, y, z + self._grasp_offset, yaw, "grasp")),
            (
                "close gripper",
                lambda: self._iface.gripper_to(
                    [self._gripper_close_rad, self._gripper_close_rad]
                ),
            ),
            ("lift", lambda: self._go(x, y, z + self._lift, yaw, "lift")),
            (
                f"above bin {bin_id}",
                lambda: self._go(bx, by, drop_z, yaw, f"above {bin_id}"),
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

        self.get_logger().info(f"✓ Sorted grade {grade.grade} into {bin_id}.")
        return True


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = SortController()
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
