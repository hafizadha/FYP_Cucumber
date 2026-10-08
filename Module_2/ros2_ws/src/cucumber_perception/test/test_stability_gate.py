"""Unit tests for the Week 2 stability gate (ROS-free)."""
import math

from cucumber_perception.stability import StabilityGate


def test_requires_consecutive_still_frames():
    gate = StabilityGate(required_frames=3, eps_centroid_px=2.0, eps_area_frac=0.05)
    t = 0.0
    assert gate.update((10.0, 10.0), 1000, t) is False  # first frame never settles
    t += 0.1
    assert gate.update((10.5, 10.5), 1010, t) is False  # count=2
    t += 0.1
    assert gate.update((10.2, 10.0), 1005, t) is True  # count=3 -> settle


def test_centroid_jump_resets_counter():
    gate = StabilityGate(required_frames=3, eps_centroid_px=2.0, eps_area_frac=0.05)
    gate.update((10.0, 10.0), 1000, 0.0)
    gate.update((10.1, 10.1), 1000, 0.1)
    # jump > eps -> counter resets to 1
    assert gate.update((100.0, 100.0), 1000, 0.2) is False
    assert gate.count == 1
    assert gate.update((100.1, 100.0), 1000, 0.3) is False
    assert gate.update((100.0, 100.1), 1000, 0.4) is True


def test_area_change_resets_counter():
    gate = StabilityGate(required_frames=2, eps_centroid_px=5.0, eps_area_frac=0.05)
    gate.update((0.0, 0.0), 1000, 0.0)
    # 20% area change > 5% -> reset
    assert gate.update((0.0, 0.0), 1200, 0.1) is False
    assert gate.count == 1
    assert gate.update((0.0, 0.0), 1210, 0.2) is True


def test_reset_clears_state():
    gate = StabilityGate(required_frames=2, eps_centroid_px=5.0, eps_area_frac=0.05)
    gate.update((0.0, 0.0), 1000, 0.0)
    gate.update((0.0, 0.0), 1000, 0.1)
    gate.reset()
    assert gate.count == 0
    assert gate.tracking is False
    assert gate.update((0.0, 0.0), 1000, 0.2) is False


def test_timeout_fallback_settles_unstable_track():
    gate = StabilityGate(
        required_frames=5, eps_centroid_px=0.0, eps_area_frac=0.0, timeout_s=1.0
    )
    gate.update((0.0, 0.0), 1000, 0.0)
    # Always moving/never still, but the track is old enough.
    assert gate.update((1.0, 0.0), 1100, 0.5) is False
    assert gate.update((2.0, 0.0), 1200, 1.1) is True


def test_epsilons_are_inclusive():
    gate = StabilityGate(required_frames=2, eps_centroid_px=5.0, eps_area_frac=0.05)
    gate.update((0.0, 0.0), 1000, 0.0)
    # exactly at the epsilon should count as still
    assert gate.update((5.0, 0.0), 1050, 0.1) is True
    assert math.isclose(gate.count, gate.required_frames)
