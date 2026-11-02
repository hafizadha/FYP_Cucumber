"""Frame scheduling regressions; no models, camera, or ROS context needed."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cucumber_perception.color_forward_node import ColorForwardNode
from cucumber_perception.cucumber_seg_node import CucumberSegNode


def test_forward_burst_keeps_only_latest_original_message():
    publisher = Mock()
    publisher.get_subscription_count.return_value = 1
    node = SimpleNamespace(_latest=None, _publisher=publisher)
    frames = [object() for _ in range(30)]
    for frame in frames:
        ColorForwardNode._on_image(node, frame)
    ColorForwardNode._forward(node)
    publisher.publish.assert_called_once_with(frames[-1])
    assert publisher.publish.call_args.args[0] is frames[-1]
    # A stopped camera must not repeatedly publish its last observation.
    ColorForwardNode._forward(node)
    assert publisher.publish.call_count == 1


def test_forward_without_subscribers_discards_old_frame():
    publisher = Mock()
    publisher.get_subscription_count.return_value = 0
    node = SimpleNamespace(_latest=object(), _publisher=publisher)
    ColorForwardNode._forward(node)
    publisher.publish.assert_not_called()
    publisher.get_subscription_count.return_value = 1
    ColorForwardNode._forward(node)
    publisher.publish.assert_not_called()


def test_inference_timer_uses_latest_frame_once():
    process = Mock()
    node = SimpleNamespace(
        _rate_hz=15.0, _scan_enabled=True, _latest_image=None,
        _process_image=process,
    )
    frames = [object() for _ in range(10)]
    for frame in frames:
        CucumberSegNode._on_image(node, frame)
    CucumberSegNode._process_latest(node)
    CucumberSegNode._process_latest(node)
    process.assert_called_once_with(frames[-1])


def test_scan_latch_discards_queued_frame():
    node = SimpleNamespace(
        _scan_enabled=True, _latest_image=object(), get_logger=lambda: Mock(),
    )
    CucumberSegNode._on_scan_enable(node, SimpleNamespace(data=False))
    assert node._latest_image is None
    assert not node._scan_enabled
    CucumberSegNode._on_scan_enable(node, SimpleNamespace(data=True))
    assert node._latest_image is None


@pytest.mark.parametrize('subscribers,elapsed,plots', [(0, 1.0, 0), (1, 0.1, 0), (1, 0.3, 1)])
def test_preview_throttle_does_not_throttle_detections(monkeypatch, subscribers, elapsed, plots):
    from cucumber_perception import cucumber_seg_node as module

    monkeypatch.setattr(module.time, 'monotonic', lambda: 10.0 + elapsed)
    result = SimpleNamespace(plot=Mock(return_value='preview'))
    vis_pub = Mock()
    vis_pub.get_subscription_count.return_value = subscribers
    detection = object()
    node = SimpleNamespace(
        _scan_enabled=True, _paused_until=0.0,
        _bridge=SimpleNamespace(imgmsg_to_cv2=Mock(return_value='pixels')),
        _model=SimpleNamespace(predict=Mock(return_value=[result])),
        _imgsz=1024, _conf=0.8, _iou=0.7, _retina_masks=True, _device='',
        _vis_rate_hz=5.0, _last_vis=10.0, _publish_vis=True, _vis_pub=vis_pub,
        _publish_vis_frame=Mock(),
        _extract_detections=Mock(return_value={'conf': [0.95]}),
        _build_detection=Mock(return_value=detection), _det_pub=Mock(),
    )
    CucumberSegNode._process_image(node, SimpleNamespace(header='original stamp'))
    assert result.plot.call_count == plots
    node._det_pub.publish.assert_called_once_with(detection)
    assert node._model.predict.call_args.kwargs['imgsz'] == 1024
    assert node._model.predict.call_args.kwargs['source'] == 'pixels'
