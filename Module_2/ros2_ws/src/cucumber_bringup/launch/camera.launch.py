#!/usr/bin/env python3
"""
Bring up the Orbbec Astra/Gemini camera driver (PLAN.md Week 1).

Wraps a copy of ``orbbec_camera``'s ``gemini.launch.xml`` and exposes the
arguments that matter for the grading pipeline. The copy adds ``respawn="true"``
to the camera node: the Orbbec driver aborts (SIGABRT) while re-initialising
after a USB disconnect, which kills the whole perception pipeline. Respawn lets
the camera recover automatically once the USB link is back.

The driver applies auto-exposure at startup but not auto white balance, so this
file always calls ``set_auto_white_balance`` once the camera is up.

Expected topics (namespace ``camera_name``):

  * /camera/color/image_raw
  * /camera/depth/image_raw
  * /camera/color/camera_info
  * TF: camera_link -> ... -> camera_color_optical_frame
"""
from __future__ import annotations

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    ExecuteProcess,
    IncludeLaunchDescription,
)
from launch.launch_description_sources import FrontendLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution


def generate_launch_description() -> LaunchDescription:
    bringup_share = get_package_share_directory("cucumber_bringup")
    camera_xml = PathJoinSubstitution(
        [bringup_share, "launch", "orbbec_gemini_respawn.launch.xml"]
    )

    args = [
        DeclareLaunchArgument("camera_name", default_value="camera"),
        DeclareLaunchArgument("serial_number", default_value=""),
        DeclareLaunchArgument(
            "depth_registration", default_value="true",
            description="Align depth to colour (required for pixel-aligned picking).",
        ),
        DeclareLaunchArgument("enable_point_cloud", default_value="false"),
        DeclareLaunchArgument(
            "enable_ir", default_value="false",
            description="IR stream is unused by the pipeline; off saves CPU/bandwidth.",
        ),
        DeclareLaunchArgument("color_width", default_value="640"),
        DeclareLaunchArgument("color_height", default_value="480"),
        # NOTE: this device only exposes a 30 fps profile — 15 fps makes the SDK
        # fail with "No matched video stream profile found" and the driver loops
        # on "device not connected". Keep the stock (gemini.launch.xml) rates.
        DeclareLaunchArgument(
            "color_fps", default_value="30",
            description="Device-supported colour rate (stock gemini.launch.xml=30).",
        ),
        DeclareLaunchArgument("color_format", default_value="MJPG"),
        DeclareLaunchArgument("depth_width", default_value="640"),
        DeclareLaunchArgument("depth_height", default_value="400"),
        DeclareLaunchArgument(
            "depth_fps", default_value="30",
            description="Device-supported depth rate (stock gemini.launch.xml=30).",
        ),
        DeclareLaunchArgument("depth_format", default_value="Y11"),
        DeclareLaunchArgument("publish_tf", default_value="true"),
        DeclareLaunchArgument("tf_publish_rate", default_value="10.0"),
    ]

    camera = IncludeLaunchDescription(
        FrontendLaunchDescriptionSource(camera_xml),
        launch_arguments={
            "camera_name": LaunchConfiguration("camera_name"),
            "serial_number": LaunchConfiguration("serial_number"),
            "depth_registration": LaunchConfiguration("depth_registration"),
            "enable_point_cloud": LaunchConfiguration("enable_point_cloud"),
            "enable_ir": LaunchConfiguration("enable_ir"),
            "color_width": LaunchConfiguration("color_width"),
            "color_height": LaunchConfiguration("color_height"),
            "color_fps": LaunchConfiguration("color_fps"),
            "color_format": LaunchConfiguration("color_format"),
            "depth_width": LaunchConfiguration("depth_width"),
            "depth_height": LaunchConfiguration("depth_height"),
            "depth_fps": LaunchConfiguration("depth_fps"),
            "depth_format": LaunchConfiguration("depth_format"),
            "publish_tf": LaunchConfiguration("publish_tf"),
            "tf_publish_rate": LaunchConfiguration("tf_publish_rate"),
        }.items(),
    )

    # The Orbbec driver applies auto-exposure itself but never touches auto
    # white balance, so a previously disabled AWB persists on the device. Always
    # turn it back on once the camera node exposes its control service.
    enable_awb = ExecuteProcess(
        cmd=[
            "bash",
            "-lc",
            [
                "svc=/",
                LaunchConfiguration("camera_name"),
                "/set_auto_white_balance; "
                "for _ in $(seq 1 60); do "
                'if timeout 5 ros2 service call "$svc" std_srvs/srv/SetBool '
                '"{data: true}" >/dev/null 2>&1; then '
                'echo "[camera] auto white balance enabled"; exit 0; fi; '
                "sleep 1; done; "
                'echo "[camera] could not call $svc; auto white balance unchanged"; '
                "exit 0",
            ],
        ],
        output="screen",
    )

    return LaunchDescription(args + [camera, enable_awb])
