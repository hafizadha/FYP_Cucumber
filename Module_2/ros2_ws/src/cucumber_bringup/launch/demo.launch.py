#!/usr/bin/env python3
"""Start the physical demo stack. run_demo.sh manages the sorting controller."""
from __future__ import annotations

import os

from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from launch import LaunchDescription
from launch.actions import GroupAction, IncludeLaunchDescription, LogInfo
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    bringupShare = get_package_share_directory("cucumber_bringup")
    perceptionShare = get_package_share_directory("cucumber_perception")
    telemetryShare = get_package_share_directory("cucumber_telemetry")

    missingPackages = set()
    for packageName in ("orbbec_camera", "cocoabot_moveit_config", "ros_robot_controller"):
        try:
            get_package_share_directory(packageName)
        except PackageNotFoundError:
            missingPackages.add(packageName)

    camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringupShare, "launch", "camera.launch.py")
        ),
        launch_arguments={"depth_registration": "true"}.items(),
    )
    perception = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(perceptionShare, "launch", "perception.launch.py")
        ),
        launch_arguments={
            "run_depth": "true",
            "publish_vis": "true",
            "publish_grade_images": "true",
            "vis_rate_hz": "0.0",
        }.items(),
    )
    arm = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringupShare, "launch", "cocoabot_arm.launch.py")
        ),
    )
    hardware = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringupShare, "launch", "hardware.launch.py")
        ),
    )
    systemReady = Node(
        package="cucumber_control",
        executable="system_ready",
        name="system_ready",
        output="screen",
    )
    dashboardBridge = Node(
        package="cucumber_telemetry",
        executable="dashboard_bridge",
        name="dashboard_bridge",
        output="screen",
        parameters=[os.path.join(telemetryShare, "config", "telemetry.yaml")],
    )

    actions = [
        LogInfo(msg=f"[demo] {packageName} unavailable; continuing with the available stack.")
        for packageName in sorted(missingPackages)
    ]
    if "orbbec_camera" not in missingPackages:
        actions.append(GroupAction([camera]))
    actions.append(GroupAction([perception]))
    if "cocoabot_moveit_config" not in missingPackages:
        actions.append(GroupAction([arm]))
    if not missingPackages:
        actions.extend([hardware, systemReady])
    actions.append(dashboardBridge)
    return LaunchDescription(actions)
