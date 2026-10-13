#!/usr/bin/env python3
"""
Module 1 vision bringup: camera + cucumber_perception (+ AgroBot arm).

PLAN.md Week 1 / Week 4: establishes real perception before arm integration.

By default (``with_arm:=true``) this also launches the AgroBot MoveIt stack from
``agrobot_sim_ws``, homes the arm to the ``scanning`` pose and sets the gripper
to ``partial_open``; on shutdown the gripper ``close``s and the arm returns to
``rest``. The arm requires the ``agrobot_sim_ws`` workspace to be
sourced (``run_module1.sh`` does this automatically); if the packages are not
found, the arm is skipped with a warning and vision still runs.

Pass ``hardware:=true`` to also drive the real bus servos: it includes
``hardware.launch.py`` (``ros_robot_controller`` board + ``robot_hw`` bridge),
which mirrors ``/joint_states`` onto the physical arm.
"""
from __future__ import annotations

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    bringup_share = get_package_share_directory("cucumber_bringup")
    perception_share = get_package_share_directory("cucumber_perception")

    args = [
        DeclareLaunchArgument("camera_name", default_value="camera"),
        DeclareLaunchArgument(
            "weights", default_value="",
            description="YOLOv11-seg weights (empty => Module 1 default).",
        ),
        DeclareLaunchArgument("conf", default_value="0.8"),
        DeclareLaunchArgument("process_rate_hz", default_value="10.0"),
        DeclareLaunchArgument(
            "depth_registration", default_value="true",
            description="Align depth to colour for the depth back-projection node.",
        ),
        DeclareLaunchArgument(
            "run_depth", default_value="true",
            description="Run cucumber_depth_node (Week 3 depth back-projection).",
        ),
        DeclareLaunchArgument(
            "show_window", default_value="false",
            description="Show the live cv2 XYZ/distance window (debug).",
        ),
        DeclareLaunchArgument(
            "enable_ir", default_value="false",
            description="Enable the unused IR stream (kept off to save CPU).",
        ),
        DeclareLaunchArgument(
            "color_fps", default_value="30",
            description="Camera colour rate; device only supports 30 (15 makes the driver loop).",
        ),
        DeclareLaunchArgument(
            "depth_fps", default_value="30",
            description="Camera depth rate; device only supports 30.",
        ),
        DeclareLaunchArgument(
            "with_arm", default_value="true",
            description="Launch the AgroBot arm and home it to the scanning pose.",
        ),
        DeclareLaunchArgument("arm_start_pose", default_value="scanning"),
        DeclareLaunchArgument("arm_stop_pose", default_value="rest"),
        DeclareLaunchArgument("arm_start_gripper", default_value="partial_open"),
        DeclareLaunchArgument("arm_stop_gripper", default_value="close"),
        DeclareLaunchArgument(
            "arm_rviz", default_value="false",
            description="Open RViz with the arm (heavy; opt-in for debugging).",
        ),
        DeclareLaunchArgument(
            "run_arm_home", default_value="true",
            description=(
                "Run the arm_home node inside this launch. Set false when an "
                "external coordinator (run_module1.sh) owns its lifecycle so "
                "the arm can return to rest before the stack is torn down."
            ),
        ),
        DeclareLaunchArgument(
            "hardware", default_value="false",
            description="Also drive the real bus servos from /joint_states.",
        ),
        DeclareLaunchArgument(
            "with_sort", default_value="false",
            description=(
                "Run sort_controller (Week 3 grade->sort FSM). Requires the arm; "
                "the controller holds the 'scanning' pose, same as arm_home."
            ),
        ),
        DeclareLaunchArgument("sort_scan_pose", default_value="scanning"),
        DeclareLaunchArgument("sort_approach_height_m", default_value="0.08"),
        DeclareLaunchArgument("sort_lift_height_m", default_value="0.10"),
        DeclareLaunchArgument("sort_drop_clearance_m", default_value="0.08"),
        DeclareLaunchArgument("sort_confidence_floor", default_value="0.5"),
        DeclareLaunchArgument("sort_publish_scene", default_value="true"),
        DeclareLaunchArgument("sort_constrain_orientation", default_value="true"),
        DeclareLaunchArgument("sort_grasp_roll", default_value="3.14159"),
    ]

    camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "camera.launch.py")
        ),
        launch_arguments={
            "camera_name": LaunchConfiguration("camera_name"),
            "depth_registration": LaunchConfiguration("depth_registration"),
            "enable_ir": LaunchConfiguration("enable_ir"),
            "color_fps": LaunchConfiguration("color_fps"),
            "depth_fps": LaunchConfiguration("depth_fps"),
        }.items(),
    )

    perception = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(perception_share, "launch", "perception.launch.py")
        ),
        launch_arguments={
            "color_topic": [
                "/", LaunchConfiguration("camera_name"), "/color/image_raw"
            ],
            "depth_topic": [
                "/", LaunchConfiguration("camera_name"), "/depth/image_raw"
            ],
            "camera_info_topic": [
                "/", LaunchConfiguration("camera_name"), "/color/camera_info"
            ],
            "weights": LaunchConfiguration("weights"),
            "conf": LaunchConfiguration("conf"),
            "process_rate_hz": LaunchConfiguration("process_rate_hz"),
            "run_depth": LaunchConfiguration("run_depth"),
            "show_window": LaunchConfiguration("show_window"),
        }.items(),
    )

    actions = args + [camera, perception]

    # ── AgroBot arm bringup (optional) ────────────────────────────────────────
    try:
        agrobot_share = get_package_share_directory("agrobot_moveit_config")
        get_package_share_directory("agrobot_scene")
        arm_available = True
    except Exception:  # noqa: BLE001
        arm_available = False
        print(
            "[module1_only] agrobot packages not found; skipping arm bringup. "
            "Source agrobot_sim_ws/install/setup.bash or use run_module1.sh."
        )

    if arm_available:
        arm_demo = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(agrobot_share, "launch", "demo.launch.py")
            ),
            launch_arguments={"use_rviz": LaunchConfiguration("arm_rviz")}.items(),
            condition=IfCondition(LaunchConfiguration("with_arm")),
        )
        arm_home = Node(
            package="agrobot_scene",
            executable="arm_home",
            name="arm_home",
            output="screen",
            parameters=[{
                "start_pose": ParameterValue(
                    LaunchConfiguration("arm_start_pose"), value_type=str
                ),
                "stop_pose": ParameterValue(
                    LaunchConfiguration("arm_stop_pose"), value_type=str
                ),
                "start_gripper": ParameterValue(
                    LaunchConfiguration("arm_start_gripper"), value_type=str
                ),
                "stop_gripper": ParameterValue(
                    LaunchConfiguration("arm_stop_gripper"), value_type=str
                ),
            }],
            condition=IfCondition(PythonExpression([
                "'", LaunchConfiguration("with_arm"), "' == 'true' and '",
                LaunchConfiguration("run_arm_home"), "' == 'true'",
            ])),
        )
        # Give move_group a head start; the node also waits for /move_action.
        actions += [arm_demo, TimerAction(period=8.0, actions=[arm_home])]

    # ── real hardware bridge (optional) ──────────────────────────────────────
    hardware = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "hardware.launch.py")
        ),
        condition=IfCondition(LaunchConfiguration("hardware")),
    )
    actions.append(hardware)

    # ── sort_controller (optional, Week 3) ───────────────────────────────────
    try:
        control_share = get_package_share_directory("cucumber_control")
        control_available = True
    except Exception:  # noqa: BLE001
        control_available = False
        print(
            "[module1_only] cucumber_control not found; sort_controller skipped. "
            "Build/source ros2_ws to enable with_sort."
        )

    if control_available:
        sort_params = os.path.join(control_share, "config", "sort.yaml")
        sort_controller = Node(
            package="cucumber_control",
            executable="sort_controller",
            name="sort_controller",
            output="screen",
            parameters=[
                sort_params,
                {
                    "scan_pose": ParameterValue(
                        LaunchConfiguration("sort_scan_pose"), value_type=str
                    ),
                    "approach_height_m": ParameterValue(
                        LaunchConfiguration("sort_approach_height_m"), value_type=float
                    ),
                    "lift_height_m": ParameterValue(
                        LaunchConfiguration("sort_lift_height_m"), value_type=float
                    ),
                    "drop_clearance_m": ParameterValue(
                        LaunchConfiguration("sort_drop_clearance_m"), value_type=float
                    ),
                    "confidence_floor": ParameterValue(
                        LaunchConfiguration("sort_confidence_floor"), value_type=float
                    ),
                    "publish_scene": ParameterValue(
                        LaunchConfiguration("sort_publish_scene"), value_type=bool
                    ),
                    "constrain_orientation": ParameterValue(
                        LaunchConfiguration("sort_constrain_orientation"), value_type=bool
                    ),
                    "grasp_roll": ParameterValue(
                        LaunchConfiguration("sort_grasp_roll"), value_type=float
                    ),
                },
            ],
            condition=IfCondition(LaunchConfiguration("with_sort")),
        )
        # Give move_group + camera a head start before the FSM homes to scanning.
        actions.append(TimerAction(period=10.0, actions=[sort_controller]))

    return LaunchDescription(actions)
