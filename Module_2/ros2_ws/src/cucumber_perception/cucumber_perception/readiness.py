"""Latched readiness signalling for the perception nodes.

Each perception node publishes ``True`` on a latched (``TRANSIENT_LOCAL``) Bool
topic once it is ready to do its job — for ``cucumber_seg_node`` that means the
YOLO weights are loaded. ``arm_home`` waits for these signals before it moves the
arm to the ``scanning`` pose, so the arm never starts scanning before perception
can actually detect/grade.

``TRANSIENT_LOCAL`` durability means a late subscriber still receives the last
``True`` (like ``/tf_static``), so start order does not matter.
"""
from __future__ import annotations

from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import Bool

# Latched, reliable, keep-last-1: a late joiner gets the retained True.
READY_QOS = QoSProfile(
    depth=1,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    reliability=ReliabilityPolicy.RELIABLE,
)


class ReadyPublisher:
    """Publishes a latched readiness flag on a topic."""

    def __init__(self, node: Node, topic: str) -> None:
        self._node = node
        self._topic = topic
        self._pub = node.create_publisher(Bool, topic, READY_QOS)

    def set_ready(self, ready: bool = True) -> None:
        msg = Bool()
        msg.data = bool(ready)
        self._pub.publish(msg)
        self._node.get_logger().info(
            f"READY {'published' if ready else 'cleared'} on {self._topic}"
        )
