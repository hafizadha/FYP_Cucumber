#!/usr/bin/env python3
"""Launch sort_controller alone (MoveIt + camera/perception must already be up).

Standalone driver for the grade -> pick/place loop. Expects:
  * the cocoabot MoveIt stack (``cocoabot_moveit_config/demo.launch.py``) running,
  * the perception stack publishing ``/cucumber/grade_result``.
With ``hardware:=true`` also run ``cucumber_bringup/hardware.launch.py`` for the
STM32 servo driver + robot_arm_controller bridge.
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
        DeclareLaunchArgument("bin_hover_m", default_value="0.10"),
        DeclareLaunchArgument("bin_release_m", default_value="0.03"),
        DeclareLaunchArgument("retreat_height_m", default_value="0.10"),
        DeclareLaunchArgument("confidence_floor", default_value="0.5"),
        DeclareLaunchArgument("constrain_orientation", default_value="false"),
        DeclareLaunchArgument("use_fixed_pick_z", default_value="false"),
        DeclareLaunchArgument("pick_z_fixed", default_value="0.21"),
        DeclareLaunchArgument("pick_offset_x", default_value="0.0"),
        DeclareLaunchArgument("pick_offset_y", default_value="0.0"),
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
                "bin_hover_m": ParameterValue(
                    LaunchConfiguration("bin_hover_m"), value_type=float
                ),
                "bin_release_m": ParameterValue(
                    LaunchConfiguration("bin_release_m"), value_type=float
                ),
                "retreat_height_m": ParameterValue(
                    LaunchConfiguration("retreat_height_m"), value_type=float
                ),
                "confidence_floor": ParameterValue(
                    LaunchConfiguration("confidence_floor"), value_type=float
                ),
                "constrain_orientation": ParameterValue(
                    LaunchConfiguration("constrain_orientation"), value_type=bool
                ),
                "use_fixed_pick_z": ParameterValue(
                    LaunchConfiguration("use_fixed_pick_z"), value_type=bool
                ),
                "pick_z_fixed": ParameterValue(
                    LaunchConfiguration("pick_z_fixed"), value_type=float
                ),
                "pick_offset_x": ParameterValue(
                    LaunchConfiguration("pick_offset_x"), value_type=float
                ),
                "pick_offset_y": ParameterValue(
                    LaunchConfiguration("pick_offset_y"), value_type=float
                ),
            },
        ],
    )

    return LaunchDescription(args + [node])
