#!/usr/bin/env python3
"""Real cocoabot hardware bringup: servo board + joint-state -> servo bridge.

The MoveIt stack stays on mock hardware (as in the cocoabot reference), so its
commanded trajectories appear on ``/joint_states``; cocoabot's own
``robot_arm_controller`` mirrors those angles onto the physical bus servos via
``ros_robot_controller``.

Chain:
    MoveIt -> ... -> /joint_states -> robot_arm_controller
           -> /ros_robot_controller/bus_servo/set_state
           -> ros_robot_controller (serial) -> bus servos

Both ``ros_robot_controller`` and ``robot_arm_controller`` come from
``cocoabot_ws`` (read-only) and must be sourced before launching.

Startup ordering: the serial board driver starts immediately, but the
``robot_arm_controller`` bridge is held back until the rest of the stack reports
READY on ``/cucumber/system_ready`` (via ``system_ready --wait-only``), so the
physical arm does not mirror boot-time joint states before MoveIt/camera/
perception are up. No file in ``cocoabot_ws`` is modified.
"""
from __future__ import annotations

import os

from ament_index_python.packages import (
    get_package_prefix,
    get_package_share_directory,
)
from launch import LaunchDescription
from launch.actions import (
    ExecuteProcess,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
    RegisterEventHandler,
)
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch_ros.actions import Node


def _bridge_on_ready(context, bridge_node):
    """Start the servo bridge only if the readiness gate exited successfully."""
    event = getattr(context.locals, "event", None)
    rc = getattr(event, "returncode", 1) if event is not None else 1
    if rc == 0:
        return [
            LogInfo(msg="[hardware] system READY; starting robot_arm_controller."),
            bridge_node,
        ]
    return [
        LogInfo(
            msg=f"[hardware] readiness gate failed (rc={rc}); "
            "robot_arm_controller NOT started."
        )
    ]


def generate_launch_description() -> LaunchDescription:
    actions = []

    # ── low-level servo board driver (external package, cocoabot_ws) ───────────
    try:
        controller_share = get_package_share_directory("ros_robot_controller")
        actions.append(
            IncludeLaunchDescription(
                AnyLaunchDescriptionSource(
                    controller_share + "/launch/ros_robot_controller.launch.xml"
                )
            )
        )
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] ros_robot_controller not found; source "
                "cocoabot_ws/install/setup.bash."
            )
        )

    # ── joint-state -> bus-servo bridge (cocoabot's robot_arm_controller) ──────
    bridge = None
    try:
        get_package_share_directory("ros_robot_controller")
        bridge = Node(
            package="ros_robot_controller",
            executable="robot_arm_controller",
            name="robot_arm_controller",
            output="screen",
        )
    except Exception:  # noqa: BLE001
        actions.append(
            LogInfo(
                msg="[hardware] ros_robot_controller not found; source "
                "cocoabot_ws/install/setup.bash."
            )
        )

    if bridge is not None:
        # Hold the bridge until /cucumber/system_ready flips true.
        gate = None
        try:
            ready_exe = os.path.join(
                get_package_prefix("cucumber_control"),
                "lib",
                "cucumber_control",
                "system_ready",
            )
            gate = ExecuteProcess(
                cmd=[
                    ready_exe,
                    "--wait-only",
                    "--ros-args",
                    "-p", "ready_topic:=/cucumber/system_ready",
                    "-p", "timeout_s:=300.0",
                ],
                output="screen",
            )
        except Exception as exc:  # noqa: BLE001
            actions.append(
                LogInfo(
                    msg=f"[hardware] system_ready unavailable ({exc}); "
                    "starting the bridge immediately."
                )
            )

        if gate is not None:
            actions.append(gate)
            actions.append(
                RegisterEventHandler(
                    OnProcessExit(
                        target_action=gate,
                        on_exit=[
                            OpaqueFunction(
                                function=_bridge_on_ready, args=[bridge]
                            )
                        ],
                    )
                )
            )
        else:
            actions.append(bridge)

    return LaunchDescription(actions)
