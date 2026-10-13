#!/usr/bin/env python3
"""Launch the sort_controller alone (MoveIt must already be running).

Standalone Week 3 driver — expects ``agrobot_moveit_config demo.launch.py`` and
the perception stack to be up. ``module1_only.launch.py`` wires this together
with the camera + perception when ``with_sort:=true``.
"""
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
    params_file = os.path.join(share, "config", "sort.yaml")

    args = [
        DeclareLaunchArgument("scan_pose", default_value="scanning"),
        DeclareLaunchArgument("approach_height_m", default_value="0.08"),
        DeclareLaunchArgument("lift_height_m", default_value="0.10"),
        DeclareLaunchArgument("drop_clearance_m", default_value="0.08"),
        DeclareLaunchArgument("confidence_floor", default_value="0.5"),
        DeclareLaunchArgument("publish_scene", default_value="true"),
        DeclareLaunchArgument("constrain_orientation", default_value="true"),
        DeclareLaunchArgument("grasp_roll", default_value="3.14159"),
    ]

    node = Node(
        package="cucumber_control",
        executable="sort_controller",
        name="sort_controller",
        output="screen",
        parameters=[
            params_file,
            {
                "scan_pose": ParameterValue(
                    LaunchConfiguration("scan_pose"), value_type=str
                ),
                "approach_height_m": ParameterValue(
                    LaunchConfiguration("approach_height_m"), value_type=float
                ),
                "lift_height_m": ParameterValue(
                    LaunchConfiguration("lift_height_m"), value_type=float
                ),
                "drop_clearance_m": ParameterValue(
                    LaunchConfiguration("drop_clearance_m"), value_type=float
                ),
                "confidence_floor": ParameterValue(
                    LaunchConfiguration("confidence_floor"), value_type=float
                ),
                "publish_scene": ParameterValue(
                    LaunchConfiguration("publish_scene"), value_type=bool
                ),
                "constrain_orientation": ParameterValue(
                    LaunchConfiguration("constrain_orientation"), value_type=bool
                ),
                "grasp_roll": ParameterValue(
                    LaunchConfiguration("grasp_roll"), value_type=float
                ),
            },
        ],
    )

    return LaunchDescription(args + [node])
