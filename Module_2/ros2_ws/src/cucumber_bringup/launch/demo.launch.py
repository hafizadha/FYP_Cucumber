#!/usr/bin/env python3
"""
MoveIt demo bringup: camera + cucumber perception + cocoabot arm.

Camera, perception, grading, MoveIt and dashboard all run locally.

By default (``with_arm:=true``) this also launches the cocoabot MoveIt stack
(``cocoabot_moveit_config`` from ``cocoabot_ws``), homes the arm to the
``scanning`` pose and sets the gripper to ``partial_open``; on shutdown the
gripper ``close``s and the arm returns to ``rest``. The arm requires
``cocoabot_ws`` to be sourced (``run_demo.sh`` does this automatically);
if the packages are not found, the arm is skipped with a warning and vision
still runs. ``cocoabot_ws`` is read-only: only its packages are included.

Pass ``hardware:=true`` to also drive the real bus servos: it includes
``hardware.launch.py`` (``ros_robot_controller`` board + ``robot_arm_controller``
bridge), which mirrors ``/joint_states`` onto the physical arm.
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
            description="Launch the cocoabot arm and home it to the scanning pose.",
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
                "external coordinator (run_demo.sh) owns its lifecycle so "
                "the arm can return to rest before the stack is torn down."
            ),
        ),
        DeclareLaunchArgument(
            "hardware", default_value="false",
            description="Also drive the real bus servos from /joint_states.",
        ),
        DeclareLaunchArgument(
            "with_sort", default_value="true",
            description=(
                "Run demo_controller (Week 3 grade->sort FSM). Requires the arm; "
                "the controller holds the 'scanning' pose, same as arm_home."
            ),
        ),
        DeclareLaunchArgument("sort_scan_pose", default_value="scanning"),
        DeclareLaunchArgument("sort_approach_height_m", default_value="0.08"),
        DeclareLaunchArgument("sort_lift_height_m", default_value="0.10"),
        DeclareLaunchArgument("sort_pick_z_offset_m", default_value="0.0"),
        DeclareLaunchArgument("sort_confidence_floor", default_value="0.5"),
        DeclareLaunchArgument("sort_constrain_orientation", default_value="true"),
        DeclareLaunchArgument("sort_grasp_roll", default_value="3.14159"),
        # Dashboard telemetry (REST + WebSocket)
        DeclareLaunchArgument(
            "with_dashboard", default_value="true",
            description=(
                "Run dashboard_bridge (REST :8000 + WS :8765) for the laptop "
                "dashboard. Also enables the annotated YOLO preview."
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
            "publish_vis": LaunchConfiguration("publish_vis"),
            "vis_rate_hz": "0.0",
        }.items(),
    )

    actions = args + [camera, perception]

    # Cocoabot arm bringup (optional, from cocoabot_ws)
    try:
        get_package_share_directory("cocoabot_moveit_config")
        arm_available = True
    except Exception:  # noqa: BLE001
        arm_available = False
        print(
            "[demo] cocoabot_moveit_config not found; skipping arm bringup. "
            "Source cocoabot_ws/install/setup.bash or use run_demo.sh."
        )

    if arm_available:
        arm_demo = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(bringup_share, "launch", "cocoabot_arm.launch.py")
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
        # arm_home self-gates on /cucumber/system_ready before moving.
        actions += [arm_demo, arm_home]

    # Real hardware bridge (optional)
    hardware = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(bringup_share, "launch", "hardware.launch.py")
        ),
        condition=IfCondition(PythonExpression([
            "'", LaunchConfiguration("hardware"), "' == 'true' and '",
            LaunchConfiguration("with_arm"), "' == 'true' and '",
            "true" if arm_available else "false", "' == 'true'",
        ])),
    )
    actions.append(hardware)

    # MoveIt demo controller (optional)
    try:
        control_share = get_package_share_directory("cucumber_control")
        control_available = True
    except Exception:  # noqa: BLE001
        control_available = False
        print(
            "[demo] cucumber_control not found; demo_controller skipped. "
            "Build/source ros2_ws to enable with_sort."
        )

    if control_available and arm_available:
        demo_params = os.path.join(control_share, "config", "demo.yaml")
        demo_controller = Node(
            package="cucumber_control",
            executable="demo_controller",
            name="demo_controller",
            output="screen",
            parameters=[
                demo_params,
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
                    "pick_z_offset_m": ParameterValue(
                        LaunchConfiguration("sort_pick_z_offset_m"), value_type=float
                    ),
                    "confidence_floor": ParameterValue(
                        LaunchConfiguration("sort_confidence_floor"), value_type=float
                    ),
                    "constrain_orientation": ParameterValue(
                        LaunchConfiguration("sort_constrain_orientation"), value_type=bool
                    ),
                    "grasp_roll": ParameterValue(
                        LaunchConfiguration("sort_grasp_roll"), value_type=float
                    ),
                },
            ],
            condition=IfCondition(PythonExpression([
                "'", LaunchConfiguration("with_sort"), "' == 'true' and '",
                LaunchConfiguration("with_arm"), "' == 'true' and '",
                LaunchConfiguration("run_depth"), "' == 'true'",
            ])),
        )
        # demo_controller self-gates on /cucumber/system_ready before INIT.
        actions.append(demo_controller)

    # Startup readiness gate (system_ready)
    # No motion happens (arm_home, demo_controller, servo bridge) until every
    # required subsystem is up and this node publishes a latched 'true'.
    if control_available:
        require_arm = ParameterValue(
            PythonExpression([
                "'", LaunchConfiguration("with_arm"), "' == 'true' and '",
                "true" if arm_available else "false", "' == 'true'",
            ]),
            value_type=bool,
        )
        system_ready = Node(
            package="cucumber_control",
            executable="system_ready",
            name="system_ready",
            output="screen",
            parameters=[{
                "ready_topic": "/cucumber/system_ready",
                "require_arm": require_arm,
                "require_camera": True,
                "require_seg": True,
                "require_analysis": True,
                "require_depth": ParameterValue(
                    LaunchConfiguration("run_depth"), value_type=bool
                ),
            }],
        )
        actions.append(system_ready)

    # Dashboard telemetry bridge (optional)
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
