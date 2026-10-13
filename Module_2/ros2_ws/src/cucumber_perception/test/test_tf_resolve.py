"""Unit tests for the Week 3 camera -> base_link TF back-projection.

Uses a fake TF buffer so no live TF tree is needed. Skips if rclpy cannot init.
"""
import math

import pytest

try:
    import rclpy
    import tf2_ros
    from geometry_msgs.msg import TransformStamped
    from std_msgs.msg import Header

    from cucumber_perception.cucumber_depth_node import CucumberDepthNode

    _IMPORT_OK = True
except Exception:  # noqa: BLE001
    _IMPORT_OK = False


pytestmark = pytest.mark.skipif(not _IMPORT_OK, reason="rclpy/tf2 unavailable")


class _FakeBuffer:
    def __init__(self, tf=None, exc=None):
        self._tf, self._exc = tf, exc

    def lookup_transform(self, target, source, time, timeout=None):
        if self._exc is not None:
            raise self._exc
        return self._tf


def _tf(dx):
    t = TransformStamped()
    t.header.frame_id = "base_link"
    t.child_frame_id = "camera_color_optical_frame"
    t.transform.translation.x = dx
    t.transform.rotation.w = 1.0
    return t


@pytest.fixture(scope="module")
def node():
    if not rclpy.ok():
        rclpy.init()
    n = CucumberDepthNode()
    yield n
    n.destroy_node()
    if rclpy.ok():
        rclpy.shutdown()


def test_passthrough_when_target_equals_camera(node):
    node._target_frame = node._camera_frame
    x, y, z, frame = node._resolve_point(Header(), 1.0, 2.0, 3.0)
    assert (x, y, z, frame) == (1.0, 2.0, 3.0, node._camera_frame)


def test_transform_applied(node):
    node._target_frame = "base_link"
    node._tf_buffer = _FakeBuffer(_tf(0.1))
    x, y, z, frame = node._resolve_point(Header(), 1.0, 0.0, 0.0)
    assert frame == "base_link"
    assert math.isclose(x, 1.1, abs_tol=1e-6)
    assert math.isclose(y, 0.0, abs_tol=1e-6)
    assert math.isclose(z, 0.0, abs_tol=1e-6)


def test_fallback_to_camera_frame_on_tf_failure(node):
    node._target_frame = "base_link"
    node._fallback_camera = True
    node._tf_buffer = _FakeBuffer(exc=tf2_ros.LookupException("no tf"))
    x, y, z, frame = node._resolve_point(Header(), 1.0, 2.0, 3.0)
    assert frame == node._camera_frame
    assert (x, y, z) == (1.0, 2.0, 3.0)
