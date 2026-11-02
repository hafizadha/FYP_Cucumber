#!/usr/bin/env python3
"""Launch the cucumber_perception nodes (Week 1 detection + Week 2 analysis)."""
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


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
        DeclareLaunchArgument("vis_rate_hz", default_value="5.0"),
        DeclareLaunchArgument(
            "defect_model_idle_unload_s", default_value="30.0",
            description="0 keeps the defect model resident (use on the laptop).",
        ),
        DeclareLaunchArgument(
            "publish_vis", default_value="false",
            description="Publish annotated /cucumber/vis_frame (needed by the dashboard live feed).",
        ),
        DeclareLaunchArgument(
            "run_seg", default_value="true",
            description=(
                "Run the YOLO segmentation node. Set false on the robot when "
                "the seg node runs on the laptop instead."
            ),
        ),
        DeclareLaunchArgument(
            "run_analysis", default_value="true",
            description="Run the Week 2 stability-gate + analysis/grade node.",
        ),
        DeclareLaunchArgument("settle_frames", default_value="5"),
        DeclareLaunchArgument("settle_eps_centroid_px", default_value="5.0"),
        DeclareLaunchArgument("settle_eps_area_frac", default_value="0.05"),
        DeclareLaunchArgument("settle_timeout_s", default_value="3.0"),
        DeclareLaunchArgument(
            "save_output_images", default_value="true",
            description="Save grade-analysis inspection images + summary.",
        ),
        DeclareLaunchArgument(
            "output_dir", default_value="",
            description="Output folder (empty => Module_2/output/grading).",
        ),
        DeclareLaunchArgument(
            "run_depth", default_value="true",
            description="Run the Week 3 depth back-projection node.",
        ),
        DeclareLaunchArgument(
            "depth_topic", default_value="/camera/depth/image_raw",
            description="Depth image topic (requires depth_registration:=true).",
        ),
        DeclareLaunchArgument(
            "camera_info_topic", default_value="/camera/color/camera_info",
        ),
        DeclareLaunchArgument(
            "show_window", default_value="false",
            description="Show the live cv2 XYZ/distance window.",
        ),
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
                "vis_rate_hz": ParameterValue(
                    LaunchConfiguration("vis_rate_hz"), value_type=float
                ),
                "publish_vis": ParameterValue(
                    LaunchConfiguration("publish_vis"), value_type=bool
                ),
            },
        ],
        condition=IfCondition(LaunchConfiguration("run_seg")),
    )

    analysis = Node(
        package="cucumber_perception",
        executable="cucumber_analysis_node",
        name="cucumber_analysis_node",
        output="screen",
        parameters=[
            params_file,
            {
                "settle_frames": ParameterValue(
                    LaunchConfiguration("settle_frames"), value_type=int
                ),
                "settle_eps_centroid_px": ParameterValue(
                    LaunchConfiguration("settle_eps_centroid_px"), value_type=float
                ),
                "settle_eps_area_frac": ParameterValue(
                    LaunchConfiguration("settle_eps_area_frac"), value_type=float
                ),
                "settle_timeout_s": ParameterValue(
                    LaunchConfiguration("settle_timeout_s"), value_type=float
                ),
                "save_output_images": ParameterValue(
                    LaunchConfiguration("save_output_images"), value_type=bool
                ),
                "defect_model_idle_unload_s": ParameterValue(
                    LaunchConfiguration("defect_model_idle_unload_s"), value_type=float
                ),
                "output_dir": ParameterValue(
                    LaunchConfiguration("output_dir"), value_type=str
                ),
            },
        ],
        condition=IfCondition(LaunchConfiguration("run_analysis")),
    )

    depth = Node(
        package="cucumber_perception",
        executable="cucumber_depth_node",
        name="cucumber_depth_node",
        output="screen",
        parameters=[
            params_file,
            {
                "depth_topic": LaunchConfiguration("depth_topic"),
                "color_topic": LaunchConfiguration("color_topic"),
                "camera_info_topic": LaunchConfiguration("camera_info_topic"),
                "show_window": ParameterValue(
                    LaunchConfiguration("show_window"), value_type=bool
                ),
            },
        ],
        condition=IfCondition(LaunchConfiguration("run_depth")),
    )

    return LaunchDescription(args + [node, analysis, depth])
