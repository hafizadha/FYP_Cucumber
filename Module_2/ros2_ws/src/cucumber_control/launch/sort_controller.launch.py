#!/usr/bin/env python3
"""Launch the sorter against the running physical demo stack."""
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
    paramsFile = os.path.join(share, "config", "demo.yaml")

    scanPose = DeclareLaunchArgument(
        "sort_scan_pose",
        default_value="scanning",
        choices=["scanning", "detect"],
        description="Pose the arm holds while waiting for a cucumber.",
    )
    node = Node(
        package="cucumber_control",
        executable="sort_controller",
        name="sort_controller",
        output="screen",
        parameters=[
            paramsFile,
            {"scan_pose": ParameterValue(LaunchConfiguration("sort_scan_pose"), value_type=str)},
        ],
        # Leave time for goal cancellation and return to rest on shutdown.
        sigterm_timeout="45",
        sigkill_timeout="5",
    )

    return LaunchDescription([scanPose, node])
