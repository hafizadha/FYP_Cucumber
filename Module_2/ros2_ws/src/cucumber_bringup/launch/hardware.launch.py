#!/usr/bin/env python3
"""Real AgroBot hardware bringup: servo board + joint-state -> servo bridge.

The MoveIt stack stays on mock hardware (as in the cocoabot reference), so its
commanded trajectories appear on ``/joint_states``; ``robot_hw`` mirrors those
angles onto the physical bus servos via ``ros_robot_controller``.

Chain:
    MoveIt -> ... -> /joint_states -> robot_hw
           -> /ros_robot_controller/bus_servo/set_state
           -> ros_robot_controller (serial) -> bus servos

Requires the ``ros_robot_controller`` + ``ros_robot_controller_msgs`` packages
(and ``agrobot_scene``) to be sourced. If the controller is missing, it is
skipped with a warning and the bridge still starts.
"""
from __future__ import annotations

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import (
    AnyLaunchDescriptionSource,
    PythonLaunchDescriptionSource,
)
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument(
            "robot_hw_duration", default_value="0.01",
            description="Seconds allowed for the servo board to reach a pose.",
        ),
    ]

    actions = list(args)

    # ── low-level servo board driver (external package) ───────────────────────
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
                msg="[hardware] ros_robot_controller not found; source the "
                "controller workspace (e.g. cocoabot_ws/install/setup.bash)."
            )
        )

    # ── joint-state -> bus-servo bridge (agrobot_scene) ───────────────────────
    bridge = None
    try:
        get_package_share_directory("agrobot_scene")
        bridge = Node(
            package="agrobot_scene",
            executable="robot_hw",
            name="robot_hw",
            output="screen",
            parameters=[{
                "duration": ParameterValue(
                    LaunchConfiguration("robot_hw_duration"), value_type=float
                ),
            }],
        )
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] agrobot_scene not found; source agrobot_sim_ws."
            )
        )

    if bridge is not None:
        actions.append(bridge)

    return LaunchDescription(actions)
