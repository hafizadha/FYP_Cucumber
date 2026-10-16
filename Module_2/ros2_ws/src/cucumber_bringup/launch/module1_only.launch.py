#!/usr/bin/env python3
"""AgroBot vision + arm bringup.

Camera + cucumber_perception + (optional) the cocoabot arm stack + the
grade->sort loop. The arm model/MoveIt/controllers and the serial servo driver
come from the external ``cocoabot_ws`` (consumed read-only); this workspace owns
the perception, the loop controller (``cucumber_control/sort_controller``) and
the launch wiring.

Chain::

    camera -> perception -> /cucumber/grade_result
        -> sort_controller (MoveIt /move_action + gripper JTC)
        -> cocoabot ros2_control (mock) -> /joint_states
        -> robot_arm_controller -> ros_robot_controller -> bus servos

Launch args:
    with_arm:=true      bring up the cocoabot MoveIt stack (demo.launch.py)
    hardware:=true      also start the STM32 serial driver + robot_arm_controller
    with_sort:=true     run sort_controller (the grade->pick/place loop)
    arm_rviz:=true      open RViz with the arm
"""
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
        DeclareLaunchArgument("depth_registration", default_value="true"),
        DeclareLaunchArgument(
            "run_depth", default_value="false",
            description="Depth back-projection node (off: fixed-Z grasp needs no depth).",
        ),
        DeclareLaunchArgument("enable_ir", default_value="false"),
        DeclareLaunchArgument("color_fps", default_value="30"),
        DeclareLaunchArgument("depth_fps", default_value="30"),
        DeclareLaunchArgument(
            "with_arm", default_value="true",
            description="Bring up the cocoabot MoveIt arm stack.",
        ),
        DeclareLaunchArgument(
            "arm_rviz", default_value="false",
            description="Open RViz with the arm (heavy; opt-in).",
        ),
        DeclareLaunchArgument(
            "hardware", default_value="false",
            description="Enable the real bus-servo controller (ros_robot_controller).",
        ),
        DeclareLaunchArgument(
            "with_sort", default_value="true",
            description=(
                "Run sort_controller (the grade->pick/place loop). Without it a "
                "grade is published but nothing moves the arm."
            ),
        ),
        DeclareLaunchArgument("sort_scan_pose", default_value="scanning"),
        DeclareLaunchArgument("sort_approach_height_m", default_value="0.08"),
        DeclareLaunchArgument("sort_lift_height_m", default_value="0.10"),
        DeclareLaunchArgument("sort_bin_hover_m", default_value="0.10"),
        DeclareLaunchArgument("sort_bin_release_m", default_value="0.03"),
        DeclareLaunchArgument("sort_retreat_height_m", default_value="0.10"),
        DeclareLaunchArgument("sort_confidence_floor", default_value="0.5"),
        DeclareLaunchArgument("sort_constrain_orientation", default_value="false"),
        DeclareLaunchArgument("sort_use_fixed_pick_z", default_value="false"),
        DeclareLaunchArgument("sort_pick_z_fixed", default_value="0.21"),
        DeclareLaunchArgument("sort_pick_offset_x", default_value="0.0"),
        DeclareLaunchArgument("sort_pick_offset_y", default_value="0.0"),
        DeclareLaunchArgument(
            "arm_start_pose", default_value="scanning",
            description="(retained for compatibility; sort_controller owns homing)",
        ),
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
            "color_topic": ["/", LaunchConfiguration("camera_name"), "/color/image_raw"],
            "depth_topic": ["/", LaunchConfiguration("camera_name"), "/depth/image_raw"],
            "camera_info_topic": [
                "/", LaunchConfiguration("camera_name"), "/color/camera_info"
            ],
            "weights": LaunchConfiguration("weights"),
            "conf": LaunchConfiguration("conf"),
            "process_rate_hz": LaunchConfiguration("process_rate_hz"),
            "run_depth": LaunchConfiguration("run_depth"),
        }.items(),
    )

    actions = args + [camera, perception]

    # ── cocoabot MoveIt arm stack (external, read-only) ───────────────────────
    try:
        cocoabot_share = get_package_share_directory("cocoabot_moveit_config")
        arm_available = True
    except Exception:  # noqa: BLE001
        arm_available = False
        print(
            "[module1_only] cocoabot_moveit_config not found; skipping arm. "
            "Source cocoabot_ws (HARDWARE_WS) or use with_arm:=false."
        )

    if arm_available:
        # demo.launch.py = rsp + move_group + mock ros2_control + controller spawners.
        arm = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(cocoabot_share, "launch", "demo.launch.py")
            ),
            launch_arguments={
                "use_rviz": LaunchConfiguration("arm_rviz"),
            }.items(),
            condition=IfCondition(LaunchConfiguration("with_arm")),
        )
        actions.append(arm)

    # ── real hardware: STM32 serial driver + joint-state -> servo bridge ──────
    hardware = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "hardware.launch.py")
        ),
        condition=IfCondition(LaunchConfiguration("hardware")),
    )
    actions.append(hardware)

    # ── sort_controller: the grade -> pick/place loop ─────────────────────────
    try:
        control_share = get_package_share_directory("cucumber_control")
        control_available = True
    except Exception:  # noqa: BLE001
        control_available = False
        print("[module1_only] cucumber_control not found; sort_controller skipped.")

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
                    "bin_hover_m": ParameterValue(
                        LaunchConfiguration("sort_bin_hover_m"), value_type=float
                    ),
                    "bin_release_m": ParameterValue(
                        LaunchConfiguration("sort_bin_release_m"), value_type=float
                    ),
                    "retreat_height_m": ParameterValue(
                        LaunchConfiguration("sort_retreat_height_m"), value_type=float
                    ),
                    "confidence_floor": ParameterValue(
                        LaunchConfiguration("sort_confidence_floor"), value_type=float
                    ),
                    "constrain_orientation": ParameterValue(
                        LaunchConfiguration("sort_constrain_orientation"), value_type=bool
                    ),
                    "use_fixed_pick_z": ParameterValue(
                        LaunchConfiguration("sort_use_fixed_pick_z"), value_type=bool
                    ),
                    "pick_z_fixed": ParameterValue(
                        LaunchConfiguration("sort_pick_z_fixed"), value_type=float
                    ),
                    "pick_offset_x": ParameterValue(
                        LaunchConfiguration("sort_pick_offset_x"), value_type=float
                    ),
                    "pick_offset_y": ParameterValue(
                        LaunchConfiguration("sort_pick_offset_y"), value_type=float
                    ),
                },
            ],
            condition=IfCondition(LaunchConfiguration("with_sort")),
        )
        actions.append(sort_controller)

    return LaunchDescription(actions)
