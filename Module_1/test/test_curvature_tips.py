"""Known-geometry checks for endpoint extension (no YOLO weights required)."""
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest
from scipy.spatial.distance import cdist

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from curvature_analysis import _extend_tip, _extract_spine, analyze_mask


@pytest.mark.parametrize('angle', [0, 30, 60, 90, 135])
def test_ellipse_tips_follow_rotation_and_reach_boundary(angle):
    mask = np.zeros((230, 230), np.uint8)
    cv2.ellipse(mask, (115, 115), (85, 19), angle, 0, 360, 1, -1)
    result = analyze_mask(mask)
    direction = np.array([np.sin(np.deg2rad(angle)), np.cos(np.deg2rad(angle))])
    expected = np.array([115 - 85 * direction, 115 + 85 * direction])
    errors = cdist(np.array(result.tips), expected).min(axis=1)
    assert errors.max() <= 4.0
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    for tip in result.tips:
        row, col = np.rint(tip).astype(int)
        assert mask[row, col]
        assert distance[row, col] <= 1.4
    np.testing.assert_allclose(result.path[[0, -1]], result.tips)
    assert abs(result.spine_length - 170) <= 5
    assert result.ratio < 0.02


@pytest.mark.parametrize('start,finish', [(25, 155), (45, 285)])
def test_curved_caps_extend_along_local_tangent(start, finish):
    mask = np.zeros((260, 260), np.uint8)
    center = np.array([130., 130.])
    radius, width = 80, 12
    cv2.ellipse(mask, (130, 130), (radius, radius), 0, start, finish, 1, 2 * width)
    caps, expected = [], []
    for angle, sign in [(start, -1), (finish, 1)]:
        theta = np.deg2rad(angle)
        cap = center + radius * np.array([np.sin(theta), np.cos(theta)])
        cv2.circle(mask, tuple(np.rint(cap[::-1]).astype(int)), width, 1, -1)
        caps.append(cap)
        tangent = sign * np.array([np.cos(theta), -np.sin(theta)])
        expected.append(cap + width * tangent)
    result = analyze_mask(mask)
    assert cdist(np.array(result.tips), np.array(expected)).min(axis=1).max() <= 5.0
    # The reconstructed spine must remain within the segmented cucumber.
    pixels = np.rint(result.path).astype(int)
    assert mask[pixels[:, 0], pixels[:, 1]].all()


def test_spine_crosses_branch_junction_instead_of_stopping_there():
    mask = np.zeros((120, 240), np.uint8)
    cv2.rectangle(mask, (20, 50), (220, 80), 1, -1)
    cv2.rectangle(mask, (110, 30), (125, 60), 1, -1)
    path, raw = _extract_spine(mask.astype(bool))
    assert abs(raw[-1, 1] - raw[0, 1]) > 160
    assert abs(raw[-1, 0] - raw[0, 0]) < 8


def test_ray_stops_at_first_exit_instead_of_crossing_to_other_arm():
    mask = np.zeros((40, 60), bool)
    mask[10:20, 5:25] = True
    mask[10:20, 35:55] = True
    path = np.array([[15., 20.], [15., 15.], [15., 10.]])
    tip = _extend_tip(mask, path)
    np.testing.assert_array_equal(tip, [15., 24.])


def test_empty_mask_rejected():
    with pytest.raises(ValueError):
        analyze_mask(np.zeros((20, 20), bool))
