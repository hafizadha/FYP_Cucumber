#!/usr/bin/env python3
"""Real AgroBot hardware bringup (cocoabot stack, consumed read-only).

Starts:
  * ``ros_robot_controller``  — STM32 serial driver (``/dev/stm32`` @ 1 Mbaud)
  * ``robot_arm_controller``  — ``/joint_states`` -> ``SetBusServoState`` bridge

Together with the cocoabot MoveIt stack (started by ``module1_only.launch.py``)
the physical path is::

    MoveIt -> arm_group_controller (mock) -> /joint_states
           -> robot_arm_controller -> /ros_robot_controller/bus_servo/set_state
           -> ros_robot_controller (serial) -> bus servos

Requires the ``cocoabot_ws`` workspace sourced (provides ``ros_robot_controller``
and ``ros_robot_controller_msgs``). If it is missing, the nodes are skipped with
a warning.
"""
from __future__ import annotations

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    args = [
        DeclareLaunchArgument(
            "robot_hw_duration", default_value="0.01",
            description="Seconds allowed for the servo board to reach a pose.",
        ),
    ]

    actions = list(args)

    try:
        controller_share = get_package_share_directory("ros_robot_controller")
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] ros_robot_controller not found; source the "
                "cocoabot workspace (HARDWARE_WS=/home/robotic/workspaces/cocoabot_ws)."
            )
        )
        return LaunchDescription(actions)

    # STM32 serial driver.
    actions.append(
        IncludeLaunchDescription(
            AnyLaunchDescriptionSource(
                controller_share + "/launch/ros_robot_controller.launch.xml"
            )
        )
    )

    # joint_states -> bus-servo bridge (cocoabot's proven mapper).
    actions.append(
        Node(
            package="ros_robot_controller",
            executable="robot_arm_controller",
            name="robot_arm_controller",
            output="screen",
        )
    )

    return LaunchDescription(actions)
