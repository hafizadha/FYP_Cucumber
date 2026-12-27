#!/usr/bin/env python3
"""Headless-safe cocoabot arm + MoveIt bringup.

Mirrors ``cocoabot_moveit_config/demo.launch.py`` (robot state publisher,
move_group, ros2_control, controller spawners) but deliberately drops MoveIt's
3D sensor plugins.

``cocoabot_moveit_config/config/sensors_3d.yaml`` enables
``occupancy_map_monitor/DepthImageOctomapUpdater``, which pulls in MoveIt's
OpenGL/GLUT mesh filter. On a headless robot that aborts ``move_group`` at
startup (``freeglut: failed to open display``). The cucumber pipeline reads
depth straight from the Orbbec driver, and the configured MoveIt topics
(``/camera/depth_registered/points``, ``/head_mount_kinect/...``) do not exist
here, so the octomap is unused. Disabling it keeps ``/move_action`` available
for ``arm_home``/``demo_controller`` without needing an X server.

``cocoabot_ws`` stays read-only: only its config/launch packages are read.
"""
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from moveit_configs_utils import MoveItConfigsBuilder


def generate_launch_description() -> LaunchDescription:
    cocoabot_share = get_package_share_directory("cocoabot_moveit_config")
    moveit_config = MoveItConfigsBuilder(
        "cocoabot", package_name="cocoabot_moveit_config"
    ).to_moveit_configs()

    # Drop the OpenGL/GLUT-backed 3D sensors (see module docstring).
    moveit_config.sensors_3d = {}

    args = [
        DeclareLaunchArgument(
            "use_rviz", default_value="false",
            description="Open RViz with the MoveIt config (needs a real display).",
        ),
        DeclareLaunchArgument(
            "allow_trajectory_execution", default_value="true",
            description="Let move_group execute trajectories on the controllers.",
        ),
        DeclareLaunchArgument(
            "publish_monitored_planning_scene", default_value="true",
            description="Publish the monitored planning scene for RViz/debugging.",
        ),
    ]

    static_virtual_joint_tfs = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(cocoabot_share, "launch", "static_virtual_joint_tfs.launch.py")
        )
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        respawn=True,
        output="screen",
        parameters=[
            moveit_config.robot_description,
            {"publish_frequency": 15.0},
        ],
    )

    should_publish = LaunchConfiguration("publish_monitored_planning_scene")
    move_group = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[
            moveit_config.to_dict(),
            {
                "publish_robot_description_semantic": True,
                "allow_trajectory_execution": ParameterValue(
                    LaunchConfiguration("allow_trajectory_execution"),
                    value_type=bool,
                ),
                "capabilities": "",
                "disable_capabilities": "",
                "publish_planning_scene": should_publish,
                "publish_geometry_updates": should_publish,
                "publish_state_updates": should_publish,
                "publish_transforms_updates": should_publish,
                "monitor_dynamics": False,
            },
        ],
    )

    moveit_rviz = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(cocoabot_share, "launch", "moveit_rviz.launch.py")
        ),
        condition=IfCondition(LaunchConfiguration("use_rviz")),
    )

    ros2_control = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[
            moveit_config.robot_description,
            os.path.join(cocoabot_share, "config", "ros2_controllers.yaml"),
        ],
    )

    spawn_controllers = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(cocoabot_share, "launch", "spawn_controllers.launch.py")
        )
    )

    return LaunchDescription(
        args
        + [
            static_virtual_joint_tfs,
            robot_state_publisher,
            move_group,
            moveit_rviz,
            ros2_control,
            spawn_controllers,
        ]
    )
