"""The preview throttle must avoid full-frame conversions between events."""
import threading
from types import SimpleNamespace
from unittest.mock import Mock

from cucumber_telemetry import dashboard_bridge as module


def test_preview_conversion_is_bounded_by_event_rate(monkeypatch):
    convert = Mock(return_value=object())
    monkeypatch.setattr(module, '_imgmsg_to_bgr', convert)
    node = SimpleNamespace(
        _lock=threading.Lock(), _last_frame_broadcast=0.0,
        _frame_period=0.2, _live_frame_seq=0, _instance_ids=[],
        _live_url=lambda seq: f'/media/live.jpg?v={seq}', _broadcast=Mock(),
    )
    for index in range(30):
        monkeypatch.setattr(module.time, 'monotonic', lambda i=index: 10.0 + i / 30)
        module.DashboardBridge._on_live_frame(node, object())
    assert 4 <= convert.call_count <= 5
    assert convert.call_count == node._broadcast.call_count == node._live_frame_seq


def test_bad_frame_does_not_consume_preview_slot(monkeypatch):
    monkeypatch.setattr(module, '_imgmsg_to_bgr', lambda msg: None)
    monkeypatch.setattr(module.time, 'monotonic', lambda: 10.0)
    node = SimpleNamespace(
        _lock=threading.Lock(), _last_frame_broadcast=0.0,
        _frame_period=0.2, _live_frame_seq=0, _broadcast=Mock(),
    )
    module.DashboardBridge._on_live_frame(node, object())
    assert node._last_frame_broadcast == 0.0
    assert node._live_frame_seq == 0
    node._broadcast.assert_not_called()
