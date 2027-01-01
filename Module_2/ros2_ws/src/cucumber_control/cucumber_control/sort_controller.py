#!/usr/bin/env python3
"""sort_controller — owns the grade -> sort loop.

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
    actionableGrade,
    clampZ,
    downYawQuaternion,
)

# Original precise homing positions; sorting keeps its calibrated joint targets.
HOME_POSES = {
    "rest": [0.0] * 6,
    "scanning": [math.radians(degrees) for degrees in (0, 62, -69, -65, 0, 0)],
}


class DemoController(Node):
    def __init__(self) -> None:
        super().__init__("sort_controller")

        # Startup / shutdown. Sorting can be disabled without disabling homing.
        self._withSort = bool(self.declare_parameter("with_sort", True).value)
        self._startPose = str(self.declare_parameter("start_pose", "scanning").value)
        self._stopPose = str(self.declare_parameter("stop_pose", "rest").value)
        self._startGripper = str(self.declare_parameter("start_gripper", "partial_open").value)
        self._stopGripper = str(self.declare_parameter("stop_gripper", "close").value)
        self._stopDuration = float(self.declare_parameter("stop_duration", 2.0).value)
        self._gripperDuration = float(self.declare_parameter("gripper_duration", 1.5).value)
        self._atStart = False
        self._stop = threading.Event()

        # Pose / planning.
        self.declare_parameter("arm_group", "arm_group")
        self.declare_parameter("ee_link", "tcp_link")
        # Pose the arm holds while scanning for a cucumber.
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

        self._armGroup = str(self.get_parameter("arm_group").value)
        self._endEffectorLink = str(self.get_parameter("ee_link").value)
        self._scanPose = str(self.get_parameter("scan_pose").value)
        self._positionTolerance = float(self.get_parameter("pos_tol_m").value)
        self._angleTolerance = float(self.get_parameter("ang_tol_rad").value)
        self._constrainOrientation = bool(
            self.get_parameter("constrain_orientation").value
        )
        self._graspRoll = float(self.get_parameter("grasp_roll").value)
        self._approach = float(self.get_parameter("approach_height_m").value)
        self._lift = float(self.get_parameter("lift_height_m").value)
        self._graspOffset = float(self.get_parameter("grasp_depth_offset_m").value)
        self._pickZOffset = float(self.get_parameter("pick_z_offset_m").value)
        if not math.isfinite(self._pickZOffset):
            raise ValueError("pick_z_offset_m must be finite")
        self._trayZ = float(self.get_parameter("tray_z").value)
        self._trayZTol = float(self.get_parameter("tray_z_tol_m").value)
        self._confidenceFloor = float(self.get_parameter("confidence_floor").value)
        self._waitTimeout = float(self.get_parameter("wait_grade_timeout_s").value)
        self._gradeTopic = str(self.get_parameter("grade_topic").value)
        self._scanEnableTopic = str(self.get_parameter("scan_enable_topic").value)
        self._readyTopic = str(self.get_parameter("ready_topic").value)
        self._waitForReady = bool(self.get_parameter("wait_for_ready").value)
        self._readyTimeout = float(self.get_parameter("ready_timeout_s").value)
        self._readyGrace = float(self.get_parameter("ready_grace_s").value)
        self._gripperOpen = str(self.get_parameter("gripper_open").value)
        self._gripperCloseRad = float(
            self.get_parameter("gripper_close_rad").value
        )

        self._moveItInterface = MoveItInterface(
            self,
            armGroup=self._armGroup,
            endEffectorLink=self._endEffectorLink,
            velocityScaling=float(self.get_parameter("velocity_scaling").value),
            accelerationScaling=float(self.get_parameter("accel_scaling").value),
            stopEvent=self._stop,
        )

        self._scanPub = self.create_publisher(Bool, self._scanEnableTopic, 10)
        self._grade: GradeResult | None = None
        self._gradeSub = self.create_subscription(
            GradeResult, self._gradeTopic, self._onGrade, 10
        )

        # Latched startup gate (system_ready).
        self._ready = False
        self._readySub = self.create_subscription(
            Bool, self._readyTopic, self._onReady, self._readyQos()
        )

    @staticmethod
    def _readyQos() -> QoSProfile:
        return QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )

    def _onReady(self, message: Bool) -> None:
        if message.data:
            self._ready = True

    def _waitReady(self) -> bool:
        """Block until /cucumber/system_ready flips true (or timeout/stop)."""
        if not self._waitForReady:
            return True
        self.get_logger().info(
            f"Waiting for the stack to be READY on '{self._readyTopic}' ..."
        )
        deadline = time.monotonic() + self._readyTimeout
        last = 0.0
        noPubSince = None
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            now = time.monotonic()
            if self._ready:
                self.get_logger().info("System READY; starting the sort FSM.")
                return True
            # Standalone fallback: no coordinator -> don't block forever; the
            # subsequent wait_for_servers() will gate on MoveIt directly.
            if self.count_publishers(self._readyTopic) == 0:
                if noPubSince is None:
                    noPubSince = now
                elif now - noPubSince >= self._readyGrace:
                    self.get_logger().warn(
                        f"no publisher on '{self._readyTopic}'; proceeding "
                        "ungated (waiting for MoveIt directly)."
                    )
                    return True
            else:
                noPubSince = None
            if now - last >= 10.0:
                last = now
                self.get_logger().info(
                    f"still waiting for system_ready "
                    f"({now - (deadline - self._readyTimeout):.0f}s) ..."
                )
            if now >= deadline:
                self.get_logger().error(
                    f"system_ready not received within "
                    f"{self._readyTimeout:.0f}s."
                )
                return False
        return False

    # Inputs

    def _onGrade(self, message: GradeResult) -> None:
        self._grade = message

    def _takeGrade(self) -> GradeResult | None:
        """Return the pending grade iff it is a valid, actionable grasp."""
        message = self._grade
        if message is None:
            return None
        self._grade = None
        pickPoint = message.pick_xyz
        succeeded, reason = actionableGrade(
            message.grade, float(message.confidence), message.flags,
            pickPoint.x, pickPoint.y, pickPoint.z, self._confidenceFloor,
        )
        if not succeeded:
            self.get_logger().warn(f"Ignoring grade ({reason}); not moving.")
            return None
        return message

    def setScan(self, enabled: bool) -> None:
        message = Bool()
        message.data = bool(enabled)
        self._scanPub.publish(message)
        self.get_logger().info(f"scan_enable = {enabled}")



    # Pose helpers

    def _makePose(self, positionX: float, positionY: float, positionZ: float, yaw: float) -> PoseStamped:
        targetPose = PoseStamped()
        targetPose.header.frame_id = FRAME_ID
        targetPose.pose.position.x = float(positionX)
        targetPose.pose.position.y = float(positionY)
        targetPose.pose.position.z = float(positionZ)
        quaternionX, quaternionY, quaternionZ, quaternionW = downYawQuaternion(yaw, self._graspRoll)
        targetPose.pose.orientation.x = quaternionX
        targetPose.pose.orientation.y = quaternionY
        targetPose.pose.orientation.z = quaternionZ
        targetPose.pose.orientation.w = quaternionW
        return targetPose

    def _moveToPose(self, positionX, positionY, positionZ, yaw, label: str) -> bool:
        self.get_logger().info(f"── {label} ──")
        return self._moveItInterface.planToPose(
            self._makePose(positionX, positionY, positionZ, yaw),
            positionTolerance=self._positionTolerance,
            angleTolerance=self._angleTolerance,
            constrainOrientation=self._constrainOrientation,
        )

    # FSM

    def run(self) -> None:
        if not self._waitReady() or self._stop.is_set():
            self.get_logger().error("System not ready; sort_controller idle.")
            return
        if not self._moveItInterface.waitForServers():
            self.get_logger().error("Servers unavailable; sort_controller idle.")
            return
        if self._startPose not in HOME_POSES or self._stopPose not in HOME_POSES:
            self.get_logger().error("Unknown start/stop pose; not moving.")
            return
        if self._startGripper not in GRIPPER_POSES or self._stopGripper not in GRIPPER_POSES:
            self.get_logger().error("Unknown start/stop gripper state; not moving.")
            return
        if self._withSort and self._scanPose not in ARM_POSES:
            self.get_logger().error("Unknown scan pose; not moving.")
            return

        if self._withSort:
            self.setScan(False)
        self.get_logger().info(f"INIT: homing to '{self._startPose}'")
        self._atStart = self._moveItInterface.planToJoints(
            ARM_JOINTS, HOME_POSES[self._startPose], group="arm_group", timeout=120.0,
        )
        if not self._atStart or self._stop.is_set():
            return
        if not self._moveItInterface.homeGripper(self._startGripper, self._gripperDuration):
            return

        if self._withSort and not self._stop.is_set():
            if not self._moveItInterface.armTo(self._scanPose):
                self.get_logger().error("Could not reach scan pose; sorting disabled.")
            else:
                # Ignore any grade queued before startup/homing finished.
                self._grade = None
                while rclpy.ok() and not self._stop.is_set():
                    self.setScan(True)
                    grade = self._waitForGrade()
                    if grade is None:
                        break
                    self.setScan(False)
                    self.sort(grade)
                    if self._stop.is_set() or not self._moveItInterface.motionSettled:
                        break
                    if not self._moveItInterface.armTo(self._scanPose):
                        self.get_logger().error("Could not return to scan pose; sorting stopped.")
                        break

        # Vision-only mode and grade-timeout mode still keep the arm homed.
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)

    def shutdownArm(self) -> bool:
        if not self._atStart or not rclpy.ok():
            return True
        if self._withSort:
            self.setScan(False)
        if not self._moveItInterface.motionSettled:
            self.get_logger().error("Motion state unknown; skipping return-to-rest.")
            return False
        self.get_logger().info(f"Shutdown: closing gripper and returning to '{self._stopPose}'")
        self._moveItInterface.homeGripper(self._stopGripper, self._gripperDuration, cleanup=True)
        if not self._moveItInterface.motionSettled:
            return False
        return self._moveItInterface.returnToRest(HOME_POSES[self._stopPose], self._stopDuration)

    def _waitForGrade(self) -> GradeResult | None:
        deadline = (
            time.monotonic() + self._waitTimeout
            if self._waitTimeout > 0.0
            else None
        )
        while rclpy.ok() and not self._stop.is_set():
            rclpy.spin_once(self, timeout_sec=0.1)
            grade = self._takeGrade()
            if grade is not None:
                return grade
            if deadline is not None and time.monotonic() > deadline:
                self.get_logger().warn("Timed out waiting for a grade.")
                return None
        return None

    def sort(self, grade: GradeResult) -> bool:
        pickPoint = grade.pick_xyz
        positionX, positionY = float(pickPoint.x), float(pickPoint.y)
        positionZ = clampZ(float(pickPoint.z), self._trayZ, self._trayZTol) + self._pickZOffset
        yaw = float(grade.pick_angle_rad)
        sortPose = f"sort_to_bin_{grade.grade.strip().lower()}"

        self.get_logger().info(
            f"SORTING grade {grade.grade} -> {sortPose}: pick=({positionX:.3f},{positionY:.3f},{positionZ:.3f})"
            f" yaw={yaw:.2f} rad, Z offset={self._pickZOffset:+.3f} m"
        )

        steps = [
            ("open gripper", lambda: self._moveItInterface.gripper(self._gripperOpen)),
            ("pre-grasp", lambda: self._moveToPose(positionX, positionY, positionZ + self._approach, yaw, "pre-grasp")),
            ("grasp", lambda: self._moveToPose(positionX, positionY, positionZ + self._graspOffset, yaw, "grasp")),
            (
                "close gripper",
                lambda: self._moveItInterface.gripperTo([self._gripperCloseRad]),
            ),
            ("lift", lambda: self._moveToPose(positionX, positionY, positionZ + self._lift, yaw, "lift")),
            (
                f"sort to {sortPose}",
                lambda: self._moveItInterface.armTo(sortPose),
            ),
            ("open gripper", lambda: self._moveItInterface.gripper(self._gripperOpen)),
        ]

        for label, action in steps:
            if self._stop.is_set():
                self.get_logger().warn("Stop requested mid-sort; aborting.")
                return False
            if not action():
                self.get_logger().error(f"Sort aborted at: {label}")
                return False

        self.get_logger().info(f"✓ Sorted grade {grade.grade} into {sortPose}.")
        return True


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = DemoController()
    for signalNumber in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signalNumber, lambda *_: node._stop.set())

    try:
        node.run()
    finally:
        try:
            if not node.shutdownArm():
                node.get_logger().error("Return-to-rest failed; check the arm before restarting.")
        finally:
            node.destroy_node()
            if rclpy.ok():
                rclpy.shutdown()


if __name__ == "__main__":
    main()
