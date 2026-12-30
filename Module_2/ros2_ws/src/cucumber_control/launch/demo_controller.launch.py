#!/usr/bin/env python3
"""Launch the unified controller against an already-running arm and perception stack."""
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    share = get_package_share_directory("cucumber_control")
    params_file = os.path.join(share, "config", "demo.yaml")

    parameters = {
        "with_sort": ("true", bool),
        "scan_pose": ("scanning", str),
        "start_pose": (LaunchConfiguration("scan_pose"), str),
        "stop_pose": ("rest", str),
        "start_gripper": ("partial_open", str),
        "stop_gripper": ("close", str),
        "approach_height_m": ("0.08", float),
        "lift_height_m": ("0.10", float),
        "pick_z_offset_m": ("0.0", float),
        "confidence_floor": ("0.5", float),
        "constrain_orientation": ("true", bool),
        "grasp_roll": ("1.5707963267948966", float),
        "grasp_pitch": ("1.5707963267948966", float),
    }
    args = [
        DeclareLaunchArgument(name, default_value=default)
        for name, (default, _) in parameters.items()
    ]
    node = Node(
        package="cucumber_control",
        executable="demo_controller",
        name="demo_controller",
        output="screen",
        parameters=[
            params_file,
            {name: ParameterValue(LaunchConfiguration(name), value_type=kind)
             for name, (_, kind) in parameters.items()},
        ],
        # The wrapper stops this launch before stopping MoveIt and allows the
        # controller to cancel active motion and complete its return to rest.
        sigterm_timeout="45",
        sigkill_timeout="5",
    )

    return LaunchDescription(args + [node])
