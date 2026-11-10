"""The live feed must always consume raw camera pixels, never an overlay."""
from cucumber_telemetry import dashboard_bridge as module


def test_raw_camera_topics_are_accepted():
    for topic in (
        "/camera/color/image_raw",
        "/cucumber/inference/image_raw",
        "/cam2/color/image_raw",
    ):
        assert module._raw_frame_topic(topic) == topic


def test_annotated_preview_is_rejected():
    for topic in ("/cucumber/vis_frame", "/cucumber/depth/vis_frame"):
        assert module._raw_frame_topic(topic) == module.DEFAULT_RAW_FRAME_TOPIC


def test_empty_or_non_raw_topic_falls_back():
    for topic in ("", "/foo/bar", "/cucumber/detections"):
        assert module._raw_frame_topic(topic) == module.DEFAULT_RAW_FRAME_TOPIC
