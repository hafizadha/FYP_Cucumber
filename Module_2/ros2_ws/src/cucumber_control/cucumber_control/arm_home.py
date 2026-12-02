#!/usr/bin/env python3
"""Move the arm to a start pose when the launch starts and back to rest when it stops.

Startup
    Plans + executes to ``start_pose`` (default ``scanning``) through MoveIt,
    then drives the gripper to ``start_gripper`` (default ``partial_open``).

Shutdown
    Sends direct JointTrajectories to the arm/gripper controllers to reach
    ``stop_pose`` (default ``rest``) and ``stop_gripper`` (default ``close``).
    Going straight to the controllers (no MoveIt planning) makes the return
    fast and independent of ``move_group`` during shutdown.

Arm poses (degrees -> radians, tcp_joint = 0):
    scanning : joint_1=0, joint_2=62, joint_3=-69, joint_4=-65, joint_5=0
    rest     : all zeros

Gripper poses (radians, joint range 0..0.7):
    close        : 0.0   (fully closed)
    partial_open : 0.35  (half open)
    open         : 0.7   (fully open)
"""
from __future__ import annotations

import math
import signal
import threading
import time

import builtin_interfaces.msg
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from rclpy.signals import SignalHandlerOptions

from std_msgs.msg import Bool
from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint

from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    Constraints,
    JointConstraint,
    MotionPlanRequest,
    PlanningOptions,
)

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
ARM_CONTROLLER_ACTION = "/arm_group_controller/follow_joint_trajectory"

# left_gripper_joint is a <mimic> of right_gripper_joint (single servo 8), so
# only the right joint is commanded.
GRIPPER_JOINTS = ["right_gripper_joint"]
GRIPPER_CONTROLLER_ACTION = "/gripper_group_controller/follow_joint_trajectory"


def _d2r(*degrees: float) -> list[float]:
    return [math.radians(d) for d in degrees]


POSES = {
    "rest": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning": _d2r(0.0, 62.0, -69.0, -65.0, 0.0, 0.0),
}

# Gripper travel is 0..0.7 rad (see final_arm.urdf). Mirrors the SRDF
# gripper_group states.
GRIPPER_POSES = {
    "close":        [0.0],
    "partial_open": [0.35],
    "open":         [0.7],
}


class ArmHome(Node):
    def __init__(self) -> None:
        super().__init__("arm_home")
        self.declare_parameter("start_pose", "scanning")
        self.declare_parameter("stop_pose", "rest")
        self.declare_parameter("start_gripper", "partial_open")
        self.declare_parameter("stop_gripper", "close")
        self.declare_parameter("velocity_scaling", 0.3)
        self.declare_parameter("accel_scaling", 0.3)
        self.declare_parameter("stop_duration", 2.0)
        self.declare_parameter("gripper_duration", 1.5)
        # Startup gate: block until the whole stack is up before moving.
        self.declare_parameter("ready_topic", "/cucumber/system_ready")
        self.declare_parameter("wait_for_ready", True)
        self.declare_parameter("ready_timeout_s", 300.0)
        self.declare_parameter("ready_grace_s", 10.0)

        self._start_pose = str(self.get_parameter("start_pose").value)
        self._stop_pose = str(self.get_parameter("stop_pose").value)
        self._start_gripper = str(self.get_parameter("start_gripper").value)
        self._stop_gripper = str(self.get_parameter("stop_gripper").value)
        self._vel = float(self.get_parameter("velocity_scaling").value)
        self._acc = float(self.get_parameter("accel_scaling").value)
        self._stop_dur = float(self.get_parameter("stop_duration").value)
        self._grip_dur = float(self.get_parameter("gripper_duration").value)
        self._ready_topic = str(self.get_parameter("ready_topic").value)
        self._wait_for_ready = bool(self.get_parameter("wait_for_ready").value)
        self._ready_timeout = float(self.get_parameter("ready_timeout_s").value)
        self._ready_grace = float(self.get_parameter("ready_grace_s").value)

        self._move = ActionClient(self, MoveGroup, "/move_action")
        self._arm_jtc = ActionClient(self, FollowJointTrajectory, ARM_CONTROLLER_ACTION)
        self._gripper_jtc = ActionClient(
            self, FollowJointTrajectory, GRIPPER_CONTROLLER_ACTION
        )
        self._at_start = False

        # Startup readiness gate: set by system_ready (latched 'true').
        self._stop = threading.Event()
        self._ready = False
        self._ready_sub = self.create_subscription(
            Bool, self._ready_topic, self._on_ready, self._latched_qos()
        )

    @staticmethod
    def _latched_qos() -> QoSProfile:
        return QoSProfile(
            depth=1,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            reliability=ReliabilityPolicy.RELIABLE,
        )

    def _on_ready(self, msg: Bool) -> None:
        if msg.data:
            self._ready = True

    def wait_for_ready(self) -> bool:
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
            rclpy.spin_once(self, timeout_sec=0.2)
            now = time.monotonic()
            if self._ready:
                self.get_logger().info("System READY; homing the arm.")
                return True
            # Standalone fallback: no coordinator is running at all -> don't
            # block forever; let move_via_moveit wait for /move_action instead.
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
                    f"{self._ready_timeout:.0f}s; not moving."
                )
                return False
        return False

    # Startup: MoveIt plan + execute
    def move_via_moveit(self, pose: str, timeout: float = 120.0) -> bool:
        values = POSES[pose]
        if not self._move.wait_for_server(timeout_sec=timeout):
            self.get_logger().error("MoveIt /move_action unavailable")
            return False

        goal = MoveGroup.Goal()
        request = MotionPlanRequest()
        request.group_name = "arm_group"
        request.num_planning_attempts = 10
        request.allowed_planning_time = 5.0
        request.max_velocity_scaling_factor = self._vel
        request.max_acceleration_scaling_factor = self._acc
        constraints = Constraints()
        for name, value in zip(ARM_JOINTS, values):
            jc = JointConstraint()
            jc.joint_name = name
            jc.position = float(value)
            jc.tolerance_above = 0.01
            jc.tolerance_below = 0.01
            jc.weight = 1.0
            constraints.joint_constraints.append(jc)
        request.goal_constraints.append(constraints)
        options = PlanningOptions()
        options.plan_only = False
        options.replan = True
        options.replan_attempts = 3
        goal.request = request
        goal.planning_options = options

        fut = self._move.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, fut)
        handle = fut.result()
        if handle is None or not handle.accepted:
            self.get_logger().error("MoveIt goal rejected")
            return False
        res = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res, timeout_sec=timeout)
        if not res.done():
            self.get_logger().error(f"[{pose}] MoveIt plan/execute timed out")
            handle.cancel_goal_async()
            return False
        code = res.result().result.error_code.val
        ok = code == 1
        self.get_logger().info(f"[{pose}] MoveIt {'done' if ok else f'failed ({code})'}")
        return ok

    # Shutdown: direct controller trajectory (no planning)
    def move_via_jtc(self, pose: str, timeout: float = 3.0) -> bool:
        values = POSES[pose]
        if not self._arm_jtc.wait_for_server(timeout_sec=timeout):
            self.get_logger().warn("arm controller unavailable; falling back to MoveIt")
            return self.move_via_moveit(pose, timeout=2.0)

        goal = FollowJointTrajectory.Goal()
        trajectory = JointTrajectory()
        trajectory.joint_names = ARM_JOINTS
        trajectory_point = JointTrajectoryPoint()
        trajectory_point.positions = [float(v) for v in values]
        sec = int(self._stop_dur)
        trajectory_point.time_from_start = builtin_interfaces.msg.Duration(
            sec=sec, nanosec=int((self._stop_dur - sec) * 1e9)
        )
        trajectory.points = [trajectory_point]
        goal.trajectory = trajectory

        fut = self._arm_jtc.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, fut)
        handle = fut.result()
        if handle is None or not handle.accepted:
            self.get_logger().warn("arm controller goal rejected")
            return False
        res = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res, timeout_sec=self._stop_dur + 5.0)
        if not res.done():
            self.get_logger().warn("arm controller result timed out")
            handle.cancel_goal_async()
            return False
        code = res.result().result.error_code
        ok = code == FollowJointTrajectory.Result.SUCCESSFUL
        self.get_logger().info(f"[{pose}] arm controller {'done' if ok else f'failed ({code})'}")
        return ok

    # Gripper: direct controller trajectory (no planning)
    def move_gripper(self, pose: str, timeout: float = 3.0) -> bool:
        if pose not in GRIPPER_POSES:
            self.get_logger().warn(f"unknown gripper pose '{pose}'; skipping")
            return False

        values = GRIPPER_POSES[pose]
        if not self._gripper_jtc.wait_for_server(timeout_sec=timeout):
            self.get_logger().warn("gripper controller unavailable; skipping")
            return False

        goal = FollowJointTrajectory.Goal()
        trajectory = JointTrajectory()
        trajectory.joint_names = GRIPPER_JOINTS
        trajectory_point = JointTrajectoryPoint()
        trajectory_point.positions = [float(v) for v in values]
        sec = int(self._grip_dur)
        trajectory_point.time_from_start = builtin_interfaces.msg.Duration(
            sec=sec, nanosec=int((self._grip_dur - sec) * 1e9)
        )
        trajectory.points = [trajectory_point]
        goal.trajectory = trajectory

        fut = self._gripper_jtc.send_goal_async(goal)
        rclpy.spin_until_future_complete(self, fut)
        handle = fut.result()
        if handle is None or not handle.accepted:
            self.get_logger().warn("gripper controller goal rejected")
            return False
        res = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res, timeout_sec=self._grip_dur + 5.0)
        if not res.done():
            self.get_logger().warn("gripper controller result timed out")
            handle.cancel_goal_async()
            return False
        code = res.result().result.error_code
        ok = code == FollowJointTrajectory.Result.SUCCESSFUL
        self.get_logger().info(
            f"[gripper {pose}] {'done' if ok else f'failed ({code})'}"
        )
        return ok


def main() -> None:
    # Install our own signal handler so shutdown can move the arm before exiting.
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = ArmHome()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: node._stop.set())

    ready = node.wait_for_ready()
    if not ready:
        node.get_logger().error("startup: aborted (system not ready).")
    elif node._start_pose in POSES:
        node.get_logger().info(f"startup: moving to '{node._start_pose}'")
        node._at_start = node.move_via_moveit(node._start_pose)
        if node._at_start:
            node.get_logger().info(
                f"startup: setting gripper to '{node._start_gripper}'"
            )
            node.move_gripper(node._start_gripper)
    else:
        node.get_logger().error(f"unknown start_pose '{node._start_pose}'")

    while rclpy.ok() and not node._stop.is_set():
        rclpy.spin_once(node, timeout_sec=0.1)

    if node._at_start and node._stop_pose in POSES:
        node.get_logger().info(
            f"shutdown: setting gripper to '{node._stop_gripper}' and "
            f"returning to '{node._stop_pose}'"
        )
        node.move_gripper(node._stop_gripper)
        node.move_via_jtc(node._stop_pose)

    node.destroy_node()
    if rclpy.ok():
        rclpy.shutdown()


if __name__ == "__main__":
    main()
