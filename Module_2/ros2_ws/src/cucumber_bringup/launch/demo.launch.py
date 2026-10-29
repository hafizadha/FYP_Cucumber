#!/usr/bin/env python3
"""Demo bringup: camera + perception + demo_controller (all-joints-hardcoded).

Simplified viva-demo entry point. The grading pipeline (camera -> seg ->
analysis -> GradeResult) is unchanged; only the motion is simplified: the
``demo_controller`` drives the arm straight to hardcoded joint poses via the
ros2_control FollowJointTrajectory servers, with no MoveIt IK / planning /
collision checking.

Run:
    ros2 launch cucumber_bringup demo.launch.py

Requires the Orbbec workspace (camera) and cocoabot_ws (arm + controllers) to be
sourced — see Module_2/ros2_ws/README.md.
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
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description() -> LaunchDescription:
    bringup_share = get_package_share_directory("cucumber_bringup")
    perception_share = get_package_share_directory("cucumber_perception")
    control_share = get_package_share_directory("cucumber_control")

    args = [
        DeclareLaunchArgument("camera_name", default_value="camera"),
        DeclareLaunchArgument("weights", default_value=""),
        DeclareLaunchArgument("conf", default_value="0.8"),
        DeclareLaunchArgument("process_rate_hz", default_value="10.0"),
        DeclareLaunchArgument("depth_registration", default_value="true"),
        # Depth back-projection is unused by the demo (pick is hardcoded).
        DeclareLaunchArgument("run_depth", default_value="false"),
        DeclareLaunchArgument("with_arm", default_value="true"),
        DeclareLaunchArgument("run_arm_home", default_value="false"),
        DeclareLaunchArgument("arm_start_pose", default_value="scanning"),
        DeclareLaunchArgument("arm_stop_pose", default_value="rest"),
        DeclareLaunchArgument("arm_start_gripper", default_value="partial_open"),
        DeclareLaunchArgument("arm_stop_gripper", default_value="close"),
        DeclareLaunchArgument("arm_rviz", default_value="false"),
        DeclareLaunchArgument("confidence_floor", default_value="0.5"),
        DeclareLaunchArgument(
            "hardware", default_value="true",
            description=(
                "Drive the real bus servos from /joint_states (ros_robot_controller "
                "+ robot_arm_controller). Default true so the physical arm moves."
            ),
        ),
        # ── dashboard telemetry (REST + WebSocket) ───────────────────────────
        DeclareLaunchArgument(
            "with_dashboard", default_value="true",
            description=(
                "Run dashboard_bridge (REST :8000 + WS :8765) for the laptop "
                "dashboard. Also enables publish_vis so a live frame exists."
            ),
        ),
        DeclareLaunchArgument("dashboard_http_port", default_value="8000"),
        DeclareLaunchArgument("dashboard_ws_port", default_value="8765"),
        DeclareLaunchArgument(
            "dashboard_public_host", default_value="",
            description="Robot IP used in image URLs (empty => auto-detect).",
        ),
        DeclareLaunchArgument(
            "publish_vis", default_value=LaunchConfiguration("with_dashboard"),
            description="Publish annotated /cucumber/vis_frame (default: on with dashboard).",
        ),
    ]

    camera = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "camera.launch.py")
        ),
        launch_arguments={
            "camera_name": LaunchConfiguration("camera_name"),
            "depth_registration": LaunchConfiguration("depth_registration"),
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
            "publish_vis": LaunchConfiguration("publish_vis"),
        }.items(),
    )

    actions = args + [camera, perception]

    # ── cocoabot arm bringup (optional; provides the JTC controllers) ──────────
    arm_available = True
    try:
        cocoabot_share = get_package_share_directory("cocoabot_moveit_config")
    except Exception:  # noqa: BLE001
        arm_available = False
        cocoabot_share = None
        print(
            "[demo] cocoabot_moveit_config not found; skipping arm bringup. "
            "Source cocoabot_ws/install/setup.bash."
        )

    if arm_available:
        arm_demo = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(cocoabot_share, "launch", "demo.launch.py")
            ),
            launch_arguments={"use_rviz": LaunchConfiguration("arm_rviz")}.items(),
            condition=IfCondition(LaunchConfiguration("with_arm")),
        )
        arm_home = Node(
            package="cucumber_control",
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
        actions += [arm_demo, arm_home]

    # ── real hardware bridge (optional) ──────────────────────────────────────
    hardware = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "hardware.launch.py")
        ),
        condition=IfCondition(LaunchConfiguration("hardware")),
    )
    actions.append(hardware)

    # ── demo_controller (hardcoded-joint sort FSM) ────────────────────────────
    demo_params = os.path.join(control_share, "config", "demo.yaml")
    demo_controller = Node(
        package="cucumber_control",
        executable="demo_controller",
        name="demo_controller",
        output="screen",
        parameters=[
            demo_params,
            {
                "confidence_floor": ParameterValue(
                    LaunchConfiguration("confidence_floor"), value_type=float
                ),
            },
        ],
    )
    actions.append(demo_controller)

    # ── startup readiness gate (system_ready) ─────────────────────────────────
    system_ready = Node(
        package="cucumber_control",
        executable="system_ready",
        name="system_ready",
        output="screen",
        parameters=[{
            "ready_topic": "/cucumber/system_ready",
            "require_arm": ParameterValue(
                PythonExpression([
                    "'", LaunchConfiguration("with_arm"), "' == 'true' and '",
                    "true" if arm_available else "false", "' == 'true'",
                ]),
                value_type=bool,
            ),
            "require_camera": True,
            "require_seg": True,
            "require_analysis": True,
            "require_depth": ParameterValue(
                LaunchConfiguration("run_depth"), value_type=bool
            ),
        }],
    )
    actions.append(system_ready)

    # ── dashboard telemetry bridge (optional) ────────────────────────────────
    try:
        telemetry_share = get_package_share_directory("cucumber_telemetry")
        telemetry_available = True
    except Exception:  # noqa: BLE001
        telemetry_available = False
        print(
            "[demo] cucumber_telemetry not found; dashboard_bridge "
            "skipped. Build/source ros2_ws to enable with_dashboard."
        )

    if telemetry_available:
        telemetry_params = os.path.join(telemetry_share, "config", "telemetry.yaml")
        dashboard_bridge = Node(
            package="cucumber_telemetry",
            executable="dashboard_bridge",
            name="dashboard_bridge",
            output="screen",
            parameters=[
                telemetry_params,
                {
                    "http_port": ParameterValue(
                        LaunchConfiguration("dashboard_http_port"), value_type=int
                    ),
                    "ws_port": ParameterValue(
                        LaunchConfiguration("dashboard_ws_port"), value_type=int
                    ),
                    "public_host": ParameterValue(
                        LaunchConfiguration("dashboard_public_host"), value_type=str
                    ),
                },
            ],
            condition=IfCondition(LaunchConfiguration("with_dashboard")),
        )
        actions.append(dashboard_bridge)

    return LaunchDescription(actions)
