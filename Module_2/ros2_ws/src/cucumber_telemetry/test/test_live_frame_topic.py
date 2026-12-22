"""The bridge defaults to the segmentation preview and accepts raw overrides."""
from cucumber_telemetry import dashboard_bridge as module


def test_raw_camera_topics_are_accepted():
    for topic in (
        "/camera/color/image_raw",
        "/cucumber/inference/image_raw",
        "/cam2/color/image_raw",
    ):
        assert module._select_live_frame_topic(topic) == topic


def test_annotated_preview_is_selected():
    assert module._select_live_frame_topic(" /cucumber/vis_frame ") == "/cucumber/vis_frame"


def test_unsupported_topic_falls_back_to_segmentation_preview():
    for topic in ("", "/foo/bar", "/cucumber/detections", "/cucumber/depth/vis_frame"):
        assert module._select_live_frame_topic(topic) == "/cucumber/vis_frame"
