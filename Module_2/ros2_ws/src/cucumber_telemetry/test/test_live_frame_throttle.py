"""The preview throttle must avoid full-frame conversions between events."""
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
import pytest

from cucumber_telemetry import dashboard_bridge as module


@pytest.mark.parametrize("source_fps", [15, 30])
def test_preview_conversion_is_bounded_by_event_rate(monkeypatch, source_fps):
    convert = Mock(return_value=object())
    monkeypatch.setattr(module, '_imgmsg_to_bgr', convert)
    node = SimpleNamespace(
        _lock=threading.Lock(), _next_frame_at=0.0,
        _frame_period=1.0 / 15, _live_frame_seq=0, _instance_ids=[],
        _live_url=lambda seq: f'/media/live.jpg?v={seq}', _broadcast=Mock(),
    )
    for index in range(source_fps):
        jitter = 0.004 if index % 3 == 1 else 0.0
        now = 10.0 + index / source_fps + jitter
        monkeypatch.setattr(module.time, 'monotonic', lambda: now)
        module.DashboardBridge._on_live_frame(node, object())
    assert convert.call_count == 15
    assert convert.call_count == node._broadcast.call_count == node._live_frame_seq


def test_bad_frame_does_not_consume_preview_slot(monkeypatch):
    monkeypatch.setattr(module, '_imgmsg_to_bgr', lambda msg: None)
    monkeypatch.setattr(module.time, 'monotonic', lambda: 10.0)
    node = SimpleNamespace(
        _lock=threading.Lock(), _next_frame_at=0.0,
        _frame_period=0.2, _live_frame_seq=0, _broadcast=Mock(),
    )
    module.DashboardBridge._on_live_frame(node, object())
    assert node._next_frame_at == 0.0
    assert node._live_frame_seq == 0
    node._broadcast.assert_not_called()


def test_preview_jpeg_is_resized_and_reused_until_the_next_frame(monkeypatch):
    monkeypatch.setattr(module.time, 'monotonic', lambda: 10.0)
    node = SimpleNamespace(
        _lock=threading.Lock(),
        _live_jpeg_lock=threading.Lock(),
        _live_frame=np.zeros((720, 1280, 3), dtype=np.uint8),
        _live_frame_at=10.0,
        _live_frame_seq=1,
        _live_jpeg=None,
        _live_jpeg_seq=-1,
        _preview_max_width=640,
        _jpeg_quality=70,
    )
    jpeg = module.DashboardBridge._get_live_jpeg(node)
    decoded = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape == (360, 640, 3)
    assert module.DashboardBridge._get_live_jpeg(node) is jpeg

    node._live_frame = np.full_like(node._live_frame, 255)
    node._live_frame_seq += 1
    assert module.DashboardBridge._get_live_jpeg(node) != jpeg

    monkeypatch.setattr(module.time, 'monotonic', lambda: 10.0 + module.LIVE_FRAME_MAX_AGE_S + 0.1)
    assert module.DashboardBridge._get_live_jpeg(node) is None
