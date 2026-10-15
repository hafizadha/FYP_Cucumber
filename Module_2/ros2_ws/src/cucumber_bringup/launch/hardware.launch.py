#!/usr/bin/env python3
"""Real cocoabot hardware bringup: servo board + joint-state -> servo bridge.

The MoveIt stack stays on mock hardware (as in the cocoabot reference), so its
commanded trajectories appear on ``/joint_states``; cocoabot's own
``robot_arm_controller`` mirrors those angles onto the physical bus servos via
``ros_robot_controller``.

Chain:
    MoveIt -> ... -> /joint_states -> robot_arm_controller
           -> /ros_robot_controller/bus_servo/set_state
           -> ros_robot_controller (serial) -> bus servos

Both ``ros_robot_controller`` and ``robot_arm_controller`` come from
``cocoabot_ws`` (read-only) and must be sourced before launching.
"""
from __future__ import annotations

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    actions = []

    # ── low-level servo board driver (external package, cocoabot_ws) ───────────
    try:
        controller_share = get_package_share_directory("ros_robot_controller")
        actions.append(
            IncludeLaunchDescription(
                AnyLaunchDescriptionSource(
                    controller_share + "/launch/ros_robot_controller.launch.xml"
                )
            )
        )
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] ros_robot_controller not found; source "
                "cocoabot_ws/install/setup.bash."
            )
        )

    # ── joint-state -> bus-servo bridge (cocoabot's robot_arm_controller) ──────
    bridge = None
    try:
        get_package_share_directory("ros_robot_controller")
        bridge = Node(
            package="ros_robot_controller",
            executable="robot_arm_controller",
            name="robot_arm_controller",
            output="screen",
        )
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] ros_robot_controller not found; source "
                "cocoabot_ws/install/setup.bash."
            )
        )

    if bridge is not None:
        actions.append(bridge)

    return LaunchDescription(actions)
