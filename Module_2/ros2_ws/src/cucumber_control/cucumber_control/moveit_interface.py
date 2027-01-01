#!/usr/bin/env python3

#Send arm plans to MoveIt and gripper commands to its trajectory controller
from __future__ import annotations

import time

import builtin_interfaces.msg
import rclpy
from action_msgs.msg import GoalStatus
from geometry_msgs.msg import PoseStamped
from rclpy.action import ActionClient
from moveit_msgs.action import MoveGroup
from moveit_msgs.msg import (
    BoundingVolume,
    Constraints,
    MotionPlanRequest,
    OrientationConstraint,
    PlanningOptions,
    PositionConstraint,
)
from shape_msgs.msg import SolidPrimitive

from control_msgs.action import FollowJointTrajectory
from trajectory_msgs.msg import JointTrajectory, JointTrajectoryPoint


FRAME_ID = "base_link"

ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
GRIPPER_JOINTS = ["right_gripper_joint"]

ARM_POSES = {
    "rest": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning": [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    # Forward-facing detect pose from the CocoaBot SRDF.
    "detect": [0.0, 0.35, -0.55, -0.2, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920, 0.3491, 0.0698],
}

GRIPPER_POSES = {
    "open": [0.7],
    "partial_open": [0.35],
    "close": [0.0],
}

_MOVEIT_SUCCESS = 1


class MoveItInterface:
    def __init__(
        self,
        node,
        armGroup: str = "arm_group",
        endEffectorLink: str = "tcp_link",
        moveAction: str = "/move_action",
        gripperAction: str = "/gripper_group_controller/follow_joint_trajectory",
        velocityScaling: float = 0.3,
        accelerationScaling: float = 0.3,
        stopEvent=None,
    ) -> None:
        self._node = node
        self._armGroup = armGroup
        self._endEffectorLink = endEffectorLink
        self._velocityScaling = float(velocityScaling)
        self._accelerationScaling = float(accelerationScaling)
        self._stopEvent = stopEvent
        self.motionSettled = True
        self._armTrajectoryClient = ActionClient(node, FollowJointTrajectory, '/arm_group_controller/follow_joint_trajectory')

        self._move = ActionClient(node, MoveGroup, moveAction)
        self._gripper = ActionClient(node, FollowJointTrajectory, gripperAction)

    # Lifecycle

    def waitForServers(self, timeout: float = 120.0) -> bool:
        self._node.get_logger().info("Waiting for MoveIt /move_action ...")
        if not self._waitServer(self._move, timeout):
            self._node.get_logger().error(
                f"MoveIt /move_action unavailable after {timeout:.0f}s"
            )
            return False
        self._node.get_logger().info("Waiting for gripper JTC ...")
        if not self._waitServer(self._gripper, timeout):
            self._node.get_logger().error(
                f"Gripper JTC unavailable after {timeout:.0f}s"
            )
            return False
        return True

    def _stopping(self) -> bool:
        return self._stopEvent is not None and self._stopEvent.is_set()

    def _waitServer(self, client, timeout: float, cleanup: bool = False) -> bool:
        deadline = time.monotonic() + timeout
        while rclpy.ok() and (cleanup or not self._stopping()):
            if client.wait_for_server(timeout_sec=min(0.2, max(0.0, deadline - time.monotonic()))):
                return True
            if time.monotonic() >= deadline:
                break
        return False

    def _waitFuture(self, future, timeout: float | None, cleanup: bool = False) -> bool:
        deadline = None if timeout is None else time.monotonic() + timeout
        while rclpy.ok() and not future.done():
            if not cleanup and self._stopping():
                return False
            if deadline is not None and time.monotonic() >= deadline:
                return False
            rclpy.spin_once(self._node, timeout_sec=0.1)
        return future.done()

    def _executeGoal(self, client, goal, timeout, cleanup=False):
        """Wait for completion; cancel and confirm before allowing another move."""
        if not self.motionSettled or (not cleanup and self._stopping()):
            return None
        self.motionSettled = False
        goalResponseFuture = client.send_goal_async(goal)
        # An unacknowledged goal could still execute. Do not issue another goal
        # unless it was rejected or its action result is known.
        if not self._waitFuture(goalResponseFuture, 10.0, cleanup=True):
            self._node.get_logger().error("Action acknowledgement timed out; motion state unknown.")
            return None
        handle = goalResponseFuture.result()
        if handle is None:
            return None
        if not handle.accepted:
            self.motionSettled = True
            self._node.get_logger().error("Action goal rejected.")
            return None
        result = handle.get_result_async()
        if not self._waitFuture(result, timeout, cleanup=cleanup):
            cancel = handle.cancel_goal_async()
            self._waitFuture(cancel, 3.0, cleanup=True)
            self.motionSettled = (
                self._waitFuture(result, 5.0, cleanup=True)
                and self._terminalResult(result.result())
            )
            if not self.motionSettled:
                self._node.get_logger().error("Action cancellation not confirmed; refusing further motion.")
            return None
        response = result.result()
        self.motionSettled = self._terminalResult(response)
        return response.result if self.motionSettled else None

    @staticmethod
    def _terminalResult(response) -> bool:
        return response is not None and response.status in (
            GoalStatus.STATUS_SUCCEEDED, GoalStatus.STATUS_CANCELED, GoalStatus.STATUS_ABORTED,
        )

    # Pose goal (PositionConstraint + OrientationConstraint)

    def planToPose(
        self,
        pose: PoseStamped,
        positionTolerance: float = 0.01,
        angleTolerance: float = 0.1,
        constrainOrientation: bool = True,
        planOnly: bool = False,
        attempts: int = 10,
        planTime: float = 5.0,
    ) -> bool:
        """Plan + execute the arm group to ``pose`` (frame from ``pose.header``)."""
        position = pose.pose.position
        self._node.get_logger().info(
            f"[pose] -> ({position.x:.3f}, {position.y:.3f}, {position.z:.3f}) "
            f"in {pose.header.frame_id or FRAME_ID}"
        )

        request = MotionPlanRequest()
        request.group_name = self._armGroup
        request.num_planning_attempts = attempts
        request.allowed_planning_time = planTime
        request.max_velocity_scaling_factor = self._velocityScaling
        request.max_acceleration_scaling_factor = self._accelerationScaling
        request.goal_constraints.append(
            self._poseConstraints(pose, positionTolerance, angleTolerance, constrainOrientation)
        )
        return self._sendMoveGroupGoal(request, planOnly)

    def planToJoints(
        self,
        names: list,
        values: list,
        tolerance: float = 0.01,
        group: str | None = None,
        planOnly: bool = False,
        timeout: float | None = None,
        cleanup: bool = False,
    ) -> bool:
        """Plan + execute a named joint configuration (scanning/rest/...)."""
        from moveit_msgs.msg import JointConstraint

        self._node.get_logger().info(
            f"[joints] {[round(jointValue, 3) for jointValue in values]}"
        )
        request = MotionPlanRequest()
        request.group_name = group or self._armGroup
        request.num_planning_attempts = 10
        request.allowed_planning_time = 5.0
        request.max_velocity_scaling_factor = self._velocityScaling
        request.max_acceleration_scaling_factor = self._accelerationScaling
        constraints = Constraints()
        for name, value in zip(names, values):
            jointConstraint = JointConstraint()
            jointConstraint.joint_name = name
            jointConstraint.position = float(value)
            jointConstraint.tolerance_above = tolerance
            jointConstraint.tolerance_below = tolerance
            jointConstraint.weight = 1.0
            constraints.joint_constraints.append(jointConstraint)
        request.goal_constraints.append(constraints)
        return self._sendMoveGroupGoal(request, planOnly, timeout, cleanup)

    def armTo(self, name: str, planOnly: bool = False) -> bool:
        return self.planToJoints(
            ARM_JOINTS, ARM_POSES[name], group=self._armGroup, planOnly=planOnly
        )

    # Constraints

    def _poseConstraints(
        self, pose: PoseStamped, positionTolerance: float, angleTolerance: float,
        constrainOrientation: bool,
    ) -> Constraints:
        frame = pose.header.frame_id or FRAME_ID

        positionConstraint = PositionConstraint()
        positionConstraint.header.frame_id = frame
        positionConstraint.link_name = self._endEffectorLink
        boundingVolume = BoundingVolume()
        sphere = SolidPrimitive()
        sphere.type = SolidPrimitive.SPHERE
        sphere.dimensions = [float(positionTolerance)]
        boundingVolume.primitives = [sphere]
        boundingVolume.primitive_poses = [pose.pose]
        positionConstraint.constraint_region = boundingVolume
        positionConstraint.weight = 1.0

        constraints = Constraints()
        constraints.position_constraints = [positionConstraint]

        if constrainOrientation:
            orientationConstraint = OrientationConstraint()
            orientationConstraint.header.frame_id = frame
            orientationConstraint.link_name = self._endEffectorLink
            orientationConstraint.orientation = pose.pose.orientation
            orientationConstraint.absolute_x_axis_tolerance = float(angleTolerance)
            orientationConstraint.absolute_y_axis_tolerance = float(angleTolerance)
            orientationConstraint.absolute_z_axis_tolerance = float(angleTolerance)
            orientationConstraint.weight = 1.0
            constraints.orientation_constraints = [orientationConstraint]

        return constraints

    # Gripper and direct arm trajectories

    def gripper(self, state: str, duration: float = 1.0, timeout: float = 5.0,
                cleanup: bool = False) -> bool:
        positions = GRIPPER_POSES.get(state)
        if positions is None:
            self._node.get_logger().error(f"Unknown gripper state '{state}'")
            return False
        return self.gripperTo(positions, duration, timeout, cleanup)

    def gripperTo(self, positions, duration: float = 1.0, timeout: float = 5.0,
                   cleanup: bool = False) -> bool:
        return self._trajectory(self._gripper, GRIPPER_JOINTS, positions, duration, timeout, cleanup)

    def homeGripper(self, state: str, duration: float, cleanup: bool = False) -> bool:
        if not self._waitServer(self._gripper, 3.0, cleanup):
            self._node.get_logger().warn("Gripper controller unavailable.")
            return False
        return self.gripper(state, duration, cleanup=cleanup)

    def returnToRest(self, positions, duration: float) -> bool:
        if not self._waitServer(self._armTrajectoryClient, 3.0, cleanup=True):
            self._node.get_logger().warn("Arm controller unavailable; falling back to MoveIt.")
            if not self._waitServer(self._move, 2.0, cleanup=True):
                return False
            return self.planToJoints(ARM_JOINTS, positions, group="arm_group", timeout=2.0, cleanup=True)
        return self._trajectory(self._armTrajectoryClient, ARM_JOINTS, positions, duration, 5.0, True)

    def _trajectory(self, client, joints, positions, duration, timeout, cleanup):
        goal = FollowJointTrajectory.Goal()
        trajectory = JointTrajectory()
        trajectory.joint_names = joints
        point = JointTrajectoryPoint()
        point.positions = [float(jointValue) for jointValue in positions]
        seconds = int(duration)
        point.time_from_start = builtin_interfaces.msg.Duration(
            sec=seconds, nanosec=int((duration - seconds) * 1e9)
        )
        trajectory.points = [point]
        goal.trajectory = trajectory
        result = self._executeGoal(client, goal, duration + timeout, cleanup)
        return result is not None and result.error_code == FollowJointTrajectory.Result.SUCCESSFUL

    def _sendMoveGroupGoal(self, request: MotionPlanRequest, planOnly: bool, timeout=None, cleanup=False) -> bool:
        goal = MoveGroup.Goal()
        goal.request = request
        options = PlanningOptions()
        options.plan_only = bool(planOnly)
        options.replan = True
        options.replan_attempts = 3
        goal.planning_options = options
        result = self._executeGoal(self._move, goal, timeout, cleanup)
        succeeded = result is not None and result.error_code.val == _MOVEIT_SUCCESS
        self._node.get_logger().info("MoveIt done" if succeeded else "MoveIt failed or stopped")
        return succeeded
