"""
Full Gazebo + ros2_control + MoveIt2 + RViz launch.
"""

import os
import re
import subprocess
import tempfile

import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    ExecuteProcess,
    RegisterEventHandler,
    TimerAction,
)
from launch.event_handlers import OnProcessExit
from launch_ros.actions import Node
from moveit_configs_utils import MoveItConfigsBuilder


def _strip_xml_comments(text: str) -> str:
    """Remove <!-- ... --> blocks.

    gazebo_ros2_control passes the URDF via CLI as '--param robot_description:=<urdf>',
    and rcl's argument parser misreads any '<!--' in the URDF as the start of a new
    '--argument'. Stripping comments side-steps that bug.
    """
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def generate_launch_description():
    # Kill stale Gazebo processes from previous runs
    subprocess.run(["pkill", "-9", "-x", "gzserver"], capture_output=True)
    subprocess.run(["pkill", "-9", "-x", "gzclient"], capture_output=True)

    moveit_pkg = get_package_share_directory("agrobot_moveit_config")
    desc_pkg = get_package_share_directory("agrobot_description")

    xacro_file = os.path.join(moveit_pkg, "config", "agrobot.urdf.xacro")
    world_file = os.path.join(desc_pkg, "worlds", "agrobot.world")

    gz_desc = xacro.process_file(
        xacro_file,
        mappings={"use_gazebo": "true"},
    ).toxml()
    gz_desc = _strip_xml_comments(gz_desc)

    heavy_desc = gz_desc.replace(
        "package://agrobot_description/meshes/gazebo_visual/",
        "package://agrobot_description/meshes/",
    ).replace(
        "package://agrobot_description/meshes/collision/",
        "package://agrobot_description/meshes/",
    )

    desc_share = get_package_share_directory("agrobot_description")
    spawn_desc = gz_desc.replace(
        "package://agrobot_description/",
        f"file://{desc_share}/",
    )
    resolved_urdf = os.path.join(
        tempfile.gettempdir(), "agrobot_moveit_gazebo_resolved.urdf"
    )
    with open(resolved_urdf, "w") as f:
        f.write(spawn_desc)

    moveit_config = (
        MoveItConfigsBuilder("agrobot", package_name="agrobot_moveit_config")
        .robot_description(file_path="config/agrobot.urdf.xacro",
                           mappings={"use_gazebo": "true"})
        .to_moveit_configs()
    )
    moveit_config.robot_description = {"robot_description": heavy_desc}

    # ── Nodes ─────────────────────────────────────────────────────────────────

    robot_state_pub = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="screen",
        parameters=[{"robot_description": gz_desc, "use_sim_time": True}],
    )

    gazebo = ExecuteProcess(
        cmd=[
            "gazebo", "--verbose", world_file,
            "-s", "libgazebo_ros_init.so",
            "-s", "libgazebo_ros_factory.so",
            "-s", "libgazebo_ros_state.so",
        ],
        output="screen",
        # Force XWayland — Gazebo Classic's OGRE renderer freezes on native Wayland
        additional_env={
            "QT_QPA_PLATFORM": "xcb",
            "GDK_BACKEND": "x11",
        },
    )

    spawn_entity = Node(
        package="gazebo_ros",
        executable="spawn_entity.py",
        arguments=[
            "-file", resolved_urdf,
            "-entity", "agrobot",
        ],
        output="screen",
    )


    load_joint_state_broadcaster = ExecuteProcess(
        cmd=[
            "ros2", "control", "load_controller",
            "--set-state", "active",
            "joint_state_broadcaster",
        ],
        output="screen",
    )

    load_arm_controller = ExecuteProcess(
        cmd=[
            "ros2", "control", "load_controller",
            "--set-state", "active",
            "arm_group_controller",
        ],
        output="screen",
    )

    load_gripper_controller = ExecuteProcess(
        cmd=[
            "ros2", "control", "load_controller",
            "--set-state", "active",
            "gripper_group_controller",
        ],
        output="screen",
    )

    load_cutter_controller = ExecuteProcess(
        cmd=[
            "ros2", "control", "load_controller",
            "--set-state", "active",
            "cutter_group_controller",
        ],
        output="screen",
    )

    # ── MoveIt move_group + RViz (start AFTER controllers are up) ─────────────

    move_group = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[moveit_config.to_dict(), {"use_sim_time": True}],
    )

    rviz_config = os.path.join(moveit_pkg, "config", "moveit.rviz")
    rviz = Node(
        package="rviz2",
        executable="rviz2",
        arguments=["-d", rviz_config],
        output="screen",
        parameters=[
            moveit_config.robot_description,
            moveit_config.robot_description_semantic,
            moveit_config.robot_description_kinematics,
            moveit_config.planning_pipelines,
            moveit_config.joint_limits,
            {"use_sim_time": True},
        ],
    )

    # ── Sequencing: spawn -> JSB -> controllers -> move_group -> rviz ─────────

    return LaunchDescription([
        gazebo,
        robot_state_pub,
        # Wait for Gazebo to load the world before injecting the robot
        TimerAction(period=5.0, actions=[spawn_entity]),

        # joint_state_broadcaster after spawn
        RegisterEventHandler(OnProcessExit(
            target_action=spawn_entity,
            on_exit=[load_joint_state_broadcaster],
        )),

        # arm/gripper/cutter controllers after JSB
        RegisterEventHandler(OnProcessExit(
            target_action=load_joint_state_broadcaster,
            on_exit=[load_arm_controller, load_gripper_controller, load_cutter_controller],
        )),

        # move_group + RViz after controllers
        RegisterEventHandler(OnProcessExit(
            target_action=load_arm_controller,
            on_exit=[move_group, rviz],
        )),
    ])
