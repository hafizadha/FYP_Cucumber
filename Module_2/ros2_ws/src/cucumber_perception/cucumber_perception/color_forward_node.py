"""Forward fresh, unmodified colour frames at a bounded rate over Ethernet.

Depth and camera intrinsics remain on the robot's original topics. No JPEG
compression or resizing is used, so segmentation sees the original pixels.
"""
from __future__ import annotations

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image


class ColorForwardNode(Node):
    def __init__(self) -> None:
        super().__init__("color_forward_node")
        self.declare_parameter("input_topic", "/camera/color/image_raw")
        self.declare_parameter("output_topic", "/cucumber/inference/image_raw")
        self.declare_parameter("rate_hz", 15.0)
        source = str(self.get_parameter("input_topic").value)
        target = str(self.get_parameter("output_topic").value)
        rate = float(self.get_parameter("rate_hz").value)
        if not math.isfinite(rate) or rate <= 0:
            raise ValueError("rate_hz must be finite and positive")
        # Resolve remappings too: forwarding a topic to itself causes a loop.
        if self.resolve_topic_name(source) == self.resolve_topic_name(target):
            raise ValueError("input_topic and output_topic must differ")

        qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST, depth=1,
            reliability=ReliabilityPolicy.BEST_EFFORT,
        )
        self._latest: Image | None = None
        self._publisher = self.create_publisher(Image, target, qos)
        self.create_subscription(Image, source, self._on_image, qos)
        self.create_timer(1.0 / rate, self._forward)
        self.get_logger().info(f"Colour forwarding: {source} -> {target}, max {rate:g} Hz")

    def _on_image(self, msg: Image) -> None:
        self._latest = msg

    def _forward(self) -> None:
        msg, self._latest = self._latest, None
        # Do not send duplicates if the camera stops, or serialize large images
        # when no laptop is subscribed. Single-threaded executor owns the slot.
        if msg is not None and self._publisher.get_subscription_count() > 0:
            self._publisher.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = ColorForwardNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
