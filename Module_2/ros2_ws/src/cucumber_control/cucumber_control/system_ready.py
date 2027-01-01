#!/usr/bin/env python3
"""system_ready — startup readiness coordinator.

Polls the subsystems that must be live before the arm is allowed to move and
publishes a **latched** ``std_msgs/Bool`` on ``/cucumber/system_ready`` once
every required component is up. ``sort_controller`` blocks on
that topic, and the real-servo bridge (``robot_arm_controller``) is started only
after it flips.

Two modes::

    ros2 run cucumber_control system_ready                 # long-lived publisher
    ros2 run cucumber_control system_ready --wait-only ... # one-shot launch gate

Readiness is observation-only: action servers, topics and the node graph are
inspected. Nothing outside this repository is modified.

Checks (each toggleable):
  * arm/MoveIt   : /move_action + arm/gripper FollowJointTrajectory servers and
                   a live /joint_states carrying the arm joints
  * camera       : colour/depth publishers exist and at least one colour frame
                   has actually arrived
  * perception   : seg/depth/analysis publishers exist (``/cucumber/vis_frame``,
                   ``/cucumber/depth_result``, ``/cucumber/grade_result``);
                   ``/cucumber/detections`` is intentionally NOT used because it
                   is only published when a cucumber is present
  * TF (opt-in)  : camera_color_optical_frame -> base_link
"""
from __future__ import annotations

import signal
import sys
import threading
import time

import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from rclpy.signals import SignalHandlerOptions

from std_msgs.msg import Bool
from sensor_msgs.msg import Image, JointState

from control_msgs.action import FollowJointTrajectory
from moveit_msgs.action import MoveGroup

ARM_JOINTS = {
    "joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint",
    "right_gripper_joint",
}

DEFAULT_READY_TOPIC = "/cucumber/system_ready"


def _latchedQos() -> QoSProfile:
    """Transient-local, reliable, depth-1 (a single retained 'true')."""
    return QoSProfile(
        depth=1,
        durability=DurabilityPolicy.TRANSIENT_LOCAL,
        reliability=ReliabilityPolicy.RELIABLE,
    )


class SystemReady(Node):
    def __init__(self) -> None:
        super().__init__("system_ready")

        # Behaviour.
        self.declare_parameter("ready_topic", DEFAULT_READY_TOPIC)
        self.declare_parameter("timeout_s", 300.0)
        self.declare_parameter("poll_period_s", 0.5)
        self.declare_parameter("progress_every_s", 10.0)

        # What to require.
        self.declare_parameter("require_arm", True)
        self.declare_parameter("require_camera", True)
        self.declare_parameter("require_seg", True)
        self.declare_parameter("require_depth", True)
        self.declare_parameter("require_analysis", True)
        self.declare_parameter("require_tf", False)

        # Names / topics (overridable).
        self.declare_parameter("move_action", "/move_action")
        self.declare_parameter(
            "arm_controller_action",
            "/arm_group_controller/follow_joint_trajectory",
        )
        self.declare_parameter(
            "gripper_controller_action",
            "/gripper_group_controller/follow_joint_trajectory",
        )
        self.declare_parameter("joint_states_topic", "/joint_states")
        self.declare_parameter("color_topic", "/camera/color/image_raw")
        self.declare_parameter("depth_topic", "/camera/depth/image_raw")
        self.declare_parameter("color_info_topic", "/camera/color/camera_info")
        self.declare_parameter("tf_target_frame", "base_link")
        self.declare_parameter("tf_source_frame", "camera_color_optical_frame")

        self._readyTopic = str(self.get_parameter("ready_topic").value)
        self._timeout = float(self.get_parameter("timeout_s").value)
        self._period = float(self.get_parameter("poll_period_s").value)
        self._progress = float(self.get_parameter("progress_every_s").value)

        self._requireArm = bool(self.get_parameter("require_arm").value)
        self._requireCamera = bool(self.get_parameter("require_camera").value)
        self._requireSeg = bool(self.get_parameter("require_seg").value)
        self._requireDepth = bool(self.get_parameter("require_depth").value)
        self._requireAnalysis = bool(self.get_parameter("require_analysis").value)
        self._requireTf = bool(self.get_parameter("require_tf").value)

        self._moveAction = str(self.get_parameter("move_action").value)
        self._armAction = str(self.get_parameter("arm_controller_action").value)
        self._gripperAction = str(
            self.get_parameter("gripper_controller_action").value
        )
        self._jointStatesTopic = str(
            self.get_parameter("joint_states_topic").value
        )
        self._colorTopic = str(self.get_parameter("color_topic").value)
        self._depthTopic = str(self.get_parameter("depth_topic").value)
        self._colorInfoTopic = str(self.get_parameter("color_info_topic").value)
        self._tfTarget = str(self.get_parameter("tf_target_frame").value)
        self._tfSource = str(self.get_parameter("tf_source_frame").value)

        self._start = time.monotonic()
        self._lastProgress = 0.0
        self._ready = False
        self._warnedTimeout = False

        # Liveness probes
        self._move = ActionClient(self, MoveGroup, self._moveAction)
        self._arm = ActionClient(self, FollowJointTrajectory, self._armAction)
        self._gripper = ActionClient(
            self, FollowJointTrajectory, self._gripperAction
        )

        self._jointsSeen = False
        self._jointStateSubscription = self.create_subscription(
            JointState, self._jointStatesTopic, self._onJoints, 10
        )
        self._colorSeen = False
        self._colorSub = self.create_subscription(
            Image, self._colorTopic, self._onColor, qos_profile_sensor_data
        )

        self._tfBuffer = None
        if self._requireTf:
            try:
                import tf2_ros

                self._tfBuffer = tf2_ros.Buffer()
                self._tfListener = tf2_ros.TransformListener(
                    self._tfBuffer, self
                )
            except Exception as error:  # noqa: BLE001
                self.get_logger().warn(f"tf2_ros unavailable ({error}); TF check off")
                self._requireTf = False

        self._publisher = self.create_publisher(Bool, self._readyTopic, _latchedQos())
        self._timer = self.create_timer(self._period, self._tick)
        self.get_logger().info(
            f"system_ready: waiting (timeout {self._timeout:.0f}s); "
            f"publishing READY on {self._readyTopic}"
        )

    # Probes
    def _onJoints(self, message: JointState) -> None:
        if ARM_JOINTS.issubset(set(message.name)):
            self._jointsSeen = True

    def _onColor(self, _message: Image) -> None:
        self._colorSeen = True

    def _tfOk(self) -> bool:
        if self._tfBuffer is None:
            return True
        try:
            return self._tfBuffer.can_transform(
                self._tfTarget,
                self._tfSource,
                rclpy.time.Time(),
                timeout=rclpy.duration.Duration(seconds=0.0),
            )
        except Exception:  # noqa: BLE001
            return False

    def _evaluate(self) -> list[str]:
        missing: list[str] = []
        if self._requireArm:
            if not self._move.server_is_ready():
                missing.append("move_group /move_action")
            if not self._arm.server_is_ready():
                missing.append("arm_group_controller")
            if not self._gripper.server_is_ready():
                missing.append("gripper_group_controller")
            if not self._jointsSeen:
                missing.append("joint_states")

        if self._requireCamera:
            if self.count_publishers(self._colorTopic) == 0:
                missing.append(self._colorTopic)
            if self.count_publishers(self._depthTopic) == 0:
                missing.append(self._depthTopic)
            if self.count_publishers(self._colorInfoTopic) == 0:
                missing.append(self._colorInfoTopic)
            if not self._colorSeen:
                missing.append("colour frame")

        if self._requireSeg and self.count_publishers("/cucumber/vis_frame") == 0:
            missing.append("cucumber_seg_node")
        if self._requireDepth and self.count_publishers(
            "/cucumber/depth_result"
        ) == 0:
            missing.append("cucumber_depth_node")
        if self._requireAnalysis and self.count_publishers(
            "/cucumber/grade_result"
        ) == 0:
            missing.append("cucumber_analysis_node")

        if self._requireTf and not self._tfOk():
            missing.append(f"TF {self._tfSource}->{self._tfTarget}")

        return missing

    # Loop
    def _tick(self) -> None:
        missing = self._evaluate()
        if not missing:
            if not self._ready:
                self._ready = True
                self.get_logger().info(
                    "SYSTEM READY — %s" % self._summary()
                )
            self._publisher.publish(Bool(data=True))
            return

        if not self._ready:
            now = time.monotonic()
            if now - self._lastProgress >= self._progress:
                self._lastProgress = now
                elapsed = now - self._start
                self.get_logger().info(
                    f"system_ready: waiting [{elapsed:4.0f}s] missing: "
                    + ", ".join(missing)
                )
            if now - self._start >= self._timeout and not self._warnedTimeout:
                self._warnedTimeout = True
                self.get_logger().error(
                    f"system_ready: not ready after {self._timeout:.0f}s; "
                    "missing: " + ", ".join(missing)
                )

    def _summary(self) -> str:
        parts = []
        if self._requireArm:
            parts += ["move_group", "arm JTC", "gripper JTC", "joint_states"]
        if self._requireCamera:
            parts += ["camera"]
        if self._requireSeg:
            parts.append("seg")
        if self._requireDepth:
            parts.append("depth")
        if self._requireAnalysis:
            parts.append("analysis")
        if self._requireTf:
            parts.append("tf")
        return " ".join(f"{subsystem}\u2713" for subsystem in parts) if parts else "(nothing required)"


class _Waiter(Node):
    """One-shot subscriber used as a launch gate."""

    def __init__(self) -> None:
        super().__init__("system_ready_wait")
        self.declare_parameter("ready_topic", DEFAULT_READY_TOPIC)
        self.declare_parameter("timeout_s", 300.0)
        self._topic = str(self.get_parameter("ready_topic").value)
        self._timeout = float(self.get_parameter("timeout_s").value)
        self._ready = False
        self._subscription = self.create_subscription(
            Bool, self._topic, self._onReady, _latchedQos()
        )

    def _onReady(self, message: Bool) -> None:
        if message.data:
            self._ready = True


def _runWaiter() -> int:
    node = _Waiter()
    timeout = node._timeout
    stop = threading.Event()
    for signalNumber in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signalNumber, lambda *_: stop.set())

    deadline = time.monotonic() + timeout
    try:
        while rclpy.ok() and not stop.is_set():
            rclpy.spin_once(node, timeout_sec=0.2)
            if node._ready:
                node.get_logger().info("system_ready: READY (gate open)")
                return 0
            if time.monotonic() >= deadline:
                node.get_logger().error(
                    f"system_ready: gate timed out after {timeout:.0f}s"
                )
                return 1
        return 1
    finally:
        node.destroy_node()


def main() -> None:
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    if "--wait-only" in sys.argv:
        exitCode = _runWaiter()
        if rclpy.ok():
            rclpy.shutdown()
        sys.exit(exitCode)

    node = SystemReady()
    stop = threading.Event()
    for signalNumber in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signalNumber, lambda *_: stop.set())
    try:
        while rclpy.ok() and not stop.is_set():
            rclpy.spin_once(node, timeout_sec=0.1)
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
