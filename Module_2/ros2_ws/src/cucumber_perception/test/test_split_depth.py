"""The laptop must only attach fresh depth belonging to the settled track."""
import time
from collections import deque
from types import SimpleNamespace

from cucumber_perception.cucumber_analysis_node import CucumberAnalysisNode


def test_split_depth_during_grading():
    node = CucumberAnalysisNode.__new__(CucumberAnalysisNode)
    node.split_mode = True
    node._warming = False
    node._analysis_task = SimpleNamespace(done=lambda: False)
    node.gate = SimpleNamespace(eps_centroid_px=5, eps_area_frac=0.05)
    node._grasp_frame = "base_link"
    node._grasp_max_age_s = 0.5
    node._matching_ids = deque(["initial"], maxlen=32)
    node._target = ((50, 70), 100)
    node._last_depth = dict(x=0.3, y=0, z=0.4, frame="base_link",
                            instance_id="next", t=time.monotonic())
    assert node._fresh_grasp() is None
    detection = SimpleNamespace(instance_id="next", centroid_x=51,
                                centroid_y=70, mask_area=101)
    node.on_detection(detection)
    assert node._fresh_grasp() is node._last_depth
    node._last_depth["t"] -= 1
    assert node._fresh_grasp() is None
    node._last_depth["t"] = time.monotonic()
    node._last_depth["frame"] = "camera_color_optical_frame"
    assert node._fresh_grasp() is None
    node._last_depth["frame"] = "base_link"
    detection.centroid_x = 100
    node.on_detection(detection)
    assert node._fresh_grasp() is None
