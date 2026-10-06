#!/usr/bin/env python3
"""Bridge MoveIt joint states to the real AgroBot bus servos.

The MoveIt / ros2_control stack runs on ``mock_components/GenericSystem``, so
executing a plan publishes the commanded joint positions on ``/joint_states``.
This node mirrors those angles onto the physical arm by publishing
``SetBusServoState`` commands to the ``ros_robot_controller`` board.

Chain (same as the cocoabot reference):

    MoveIt -> arm_group_controller (mock) -> /joint_states
           -> robot_hw -> /ros_robot_controller/bus_servo/set_state
           -> ros_robot_controller (serial) -> bus servos

Angles are converted to servo pulses with the mapping used by
``ros_robot_controller/robot_arm_controller.py``:

    joint_1 -> servo 1                 joint_2 -> servos 2 (and 3 inverted)
    joint_3 -> servos 4 (and 5 inv.)   joint_4 -> servo 6
    joint_5 -> servo 7                 right_gripper_joint -> servo 8
    right_cutter_joint -> servo 9

Safety: nothing is commanded until a ``/joint_states`` message actually
arrives, and only joints present in the message are driven. Requires the
``ros_robot_controller`` and ``ros_robot_controller_msgs`` packages to be
sourced (see ``Module_2/README.md``).
"""
from __future__ import annotations

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

try:
    from ros_robot_controller_msgs.msg import BusServoState, SetBusServoState
except ImportError as exc:  # pragma: no cover - depends on sourced workspace
    raise RuntimeError(
        "ros_robot_controller_msgs not found. Source the hardware workspace "
        "(e.g. cocoabot_ws/install/setup.bash) before running robot_hw."
    ) from exc


# ── Joint -> servo pulse mapping (mirrors the cocoabot reference) ─────────────
# Each entry maps a joint angle in radians to a list of (servo_id, pulse).
# Pulses are clamped to the bus-servo range [0, 1000] for safety.

def _pulses_joint_1(a: float) -> list[tuple[int, int]]:
    return [(1, int((a / 3.142) * (880 - 120) + 500))]


def _pulses_joint_2(a: float) -> list[tuple[int, int]]:
    delta = int((a / 3.142) * (880 - 120))
    return [(2, delta + 120), (3, 880 - delta)]


def _pulses_joint_3(a: float) -> list[tuple[int, int]]:
    delta = int((a / 3.142) * (880 - 120))
    return [(4, 880 + delta), (5, 120 - delta)]


def _pulses_joint_4(a: float) -> list[tuple[int, int]]:
    return [(6, int((a / 3.142) * (865 - 105) + 500))]


def _pulses_joint_5(a: float) -> list[tuple[int, int]]:
    return [(7, int((a / 3.142) * (865 - 120) + 500))]


def _pulses_gripper(a: float) -> list[tuple[int, int]]:
    return [(8, 533 - int((a / 0.7) * (533 - 400)))]


def _pulses_cutter(a: float) -> list[tuple[int, int]]:
    return [(9, int((a / 0.7) * (515 - 280) + 280))]


JOINT_SERVO_MAP = {
    "joint_1": _pulses_joint_1,
    "joint_2": _pulses_joint_2,
    "joint_3": _pulses_joint_3,
    "joint_4": _pulses_joint_4,
    "joint_5": _pulses_joint_5,
    "right_gripper_joint": _pulses_gripper,
    "right_cutter_joint": _pulses_cutter,
}

PULSE_MIN, PULSE_MAX = 0, 1000


class RobotHw(Node):
    def __init__(self) -> None:
        super().__init__("robot_hw")

        self.declare_parameter("joint_states_topic", "/joint_states")
        self.declare_parameter(
            "bus_servo_topic", "/ros_robot_controller/bus_servo/set_state"
        )
        self.declare_parameter("duration", 0.01)

        joint_states_topic = self.get_parameter("joint_states_topic").value
        bus_servo_topic = self.get_parameter("bus_servo_topic").value
        self._duration = float(self.get_parameter("duration").value)

        self._bus_pub = self.create_publisher(SetBusServoState, bus_servo_topic, 1)
        self.create_subscription(
            JointState, joint_states_topic, self._on_joint_states, 10
        )
        self.get_logger().info(
            f"robot_hw bridging {joint_states_topic} -> {bus_servo_topic}"
        )

    def _on_joint_states(self, msg: JointState) -> None:
        states: list[BusServoState] = []
        for name, angle in zip(msg.name, msg.position):
            mapper = JOINT_SERVO_MAP.get(name)
            if mapper is None:
                continue
            for servo_id, pulse in mapper(float(angle)):
                pulse = max(PULSE_MIN, min(PULSE_MAX, int(pulse)))
                s = BusServoState()
                s.present_id = [1, int(servo_id)]
                s.position = [1, int(pulse)]
                states.append(s)

        if not states:
            return

        out = SetBusServoState()
        out.duration = self._duration
        out.state = states
        self._bus_pub.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = RobotHw()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
