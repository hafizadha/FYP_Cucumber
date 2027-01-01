#!/usr/bin/env python3
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from moveit_configs_utils import MoveItConfigsBuilder


def generate_launch_description() -> LaunchDescription:
    cocoabotShare = get_package_share_directory("cocoabot_moveit_config")
    moveitConfig = MoveItConfigsBuilder("cocoabot", package_name="cocoabot_moveit_config").to_moveit_configs()
    moveitConfig.sensors_3d = {} # Drop Sensor reading

    arguments = [
        DeclareLaunchArgument("use_rviz", default_value="false", description="Open RViz with the MoveIt config (needs a real display)."),
        DeclareLaunchArgument("allow_trajectory_execution", default_value="true", description="Let move_group execute trajectories on the controllers."),
        DeclareLaunchArgument("publish_monitored_planning_scene", default_value="true", description="Publish the monitored planning scene for RViz/debugging."),
    ]

    staticVirtualJointTfs = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(cocoabotShare, "launch", "static_virtual_joint_tfs.launch.py"))
    )

    robotStatePublisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        respawn=True,
        output="screen",
        parameters=[
            moveitConfig.robot_description,
            {"publish_frequency": 15.0},
        ],
    )

    shouldPublish = LaunchConfiguration("publish_monitored_planning_scene")

    moveGroup = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[
            moveitConfig.to_dict(),
            {
                "publish_robot_description_semantic": True,
                "allow_trajectory_execution": ParameterValue(LaunchConfiguration("allow_trajectory_execution"), value_type=bool),
                "capabilities": "",
                "disable_capabilities": "",
                "publish_planning_scene": shouldPublish,
                "publish_geometry_updates": shouldPublish,
                "publish_state_updates": shouldPublish,
                "publish_transforms_updates": shouldPublish,
                "monitor_dynamics": False,
            },
        ],
    )

    moveitRviz = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(cocoabotShare, "launch", "moveit_rviz.launch.py")),
        condition=IfCondition(LaunchConfiguration("use_rviz")),
    )

    ros2Control = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[
            moveitConfig.robot_description,
            os.path.join(cocoabotShare, "config", "ros2_controllers.yaml"),
        ],
    )

    spawnControllers = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(cocoabotShare, "launch", "spawn_controllers.launch.py"))
    )

    return LaunchDescription(
        arguments + [
            staticVirtualJointTfs,
            robotStatePublisher,
            moveGroup,
            moveitRviz,
            ros2Control,
            spawnControllers,
        ]
    )