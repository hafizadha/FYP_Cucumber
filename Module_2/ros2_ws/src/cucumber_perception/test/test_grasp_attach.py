"""Unit tests for the Week 3 grasp-attach freshness gate (ROS-free)."""
import time

from cucumber_perception.cucumber_analysis_node import CucumberAnalysisNode


def _bare_node(max_age: float):
    # Bypass Node.__init__ (needs an rclpy context); _fresh_grasp only reads
    # these two attributes.
    node = CucumberAnalysisNode.__new__(CucumberAnalysisNode)
    node._grasp_max_age_s = max_age
    node._grasp_frame = "base_link"
    node._last_depth = None
    return node


def _depth(x=0.5, y=0.0, z=0.2, frame="base_link", age=0.0):
    return {"x": x, "y": y, "z": z, "frame": frame, "t": time.monotonic() - age}


def test_no_depth_yet():
    assert _bare_node(0.5)._fresh_grasp() is None


def test_fresh_depth_accepted():
    node = _bare_node(0.5)
    node._last_depth = _depth()
    assert node._fresh_grasp() is not None


def test_stale_depth_rejected():
    node = _bare_node(0.5)
    node._last_depth = _depth(age=1.0)
    assert node._fresh_grasp() is None


def test_zero_point_rejected():
    node = _bare_node(0.5)
    node._last_depth = _depth(x=0.0, y=0.0, z=0.0)
    assert node._fresh_grasp() is None


def test_camera_frame_fallback_rejected():
    # A camera-frame fallback point must never be sent as pick_xyz.
    node = _bare_node(0.5)
    node._last_depth = _depth(frame="camera_color_optical_frame")
    assert node._fresh_grasp() is None
