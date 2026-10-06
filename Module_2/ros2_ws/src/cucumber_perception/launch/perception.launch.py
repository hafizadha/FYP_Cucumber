#!/usr/bin/env python3
"""Launch the cucumber_perception segmentation node (Week 1)."""
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    share = get_package_share_directory("cucumber_perception")
    params_file = os.path.join(share, "config", "perception.yaml")

    args = [
        DeclareLaunchArgument(
            "color_topic",
            default_value="/camera/color/image_raw",
            description="Colour image topic to subscribe to.",
        ),
        DeclareLaunchArgument(
            "weights", default_value="",
            description="YOLOv11-seg weights path (empty => Module 1 default).",
        ),
        DeclareLaunchArgument("conf", default_value="0.8"),
        DeclareLaunchArgument("iou", default_value="0.7"),
        DeclareLaunchArgument("imgsz", default_value="1024"),
        DeclareLaunchArgument("process_rate_hz", default_value="10.0"),
        DeclareLaunchArgument("device", default_value=""),
    ]

    node = Node(
        package="cucumber_perception",
        executable="cucumber_seg_node",
        name="cucumber_seg_node",
        output="screen",
        parameters=[
            params_file,
            {
                "color_topic": LaunchConfiguration("color_topic"),
                "weights": LaunchConfiguration("weights"),
                "conf": LaunchConfiguration("conf"),
                "iou": LaunchConfiguration("iou"),
                "imgsz": LaunchConfiguration("imgsz"),
                "process_rate_hz": LaunchConfiguration("process_rate_hz"),
                "device": LaunchConfiguration("device"),
            },
        ],
    )

    return LaunchDescription(args + [node])
