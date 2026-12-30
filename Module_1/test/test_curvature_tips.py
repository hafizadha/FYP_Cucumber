"""Check the skeleton endpoint chord on known masks."""
import sys
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
from skan import Skeleton
from skimage.morphology import skeletonize

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import curvature_analysis


def test_straight_mask_uses_skeleton_endpoints():
    mask = np.zeros((41, 120), np.uint8)
    cv2.ellipse(mask, (60, 20), (50, 10), 0, 0, 360, 1, -1)

    result = curvature_analysis.analyze_mask(mask)

    np.testing.assert_array_equal(result.path[[0, -1]], result.endpoints)
    np.testing.assert_array_equal(result.path, result.skeleton_path)
    assert result.full_skeleton[tuple(result.path.astype(int).T)].all()
    assert result.ratio < 0.01
    assert result.category == "STRAIGHT"


def test_branched_mask_scores_the_longest_skan_path():
    mask = np.zeros((125, 200), np.uint8)
    cv2.polylines(mask, [np.array([[12, 75], [86, 46], [188, 77]])], False, 1, 11)
    cv2.line(mask, (86, 46), (86, 15), 1, 9)
    graph = Skeleton(skeletonize(mask.astype(bool)).astype(np.uint8))
    lengths = graph.path_lengths()
    assert len(lengths) > 1
    longest = int(np.argmax(lengths))
    path = graph.path_coordinates(longest).astype(float)
    chord = path[-1] - path[0]
    chord_length = np.linalg.norm(chord)
    normal = np.array([chord[1], -chord[0]]) / chord_length
    distances = (path - path[0]) @ normal

    result = curvature_analysis.analyze_mask(mask)

    np.testing.assert_array_equal(result.path, path)
    np.testing.assert_allclose(result.perp_distances, distances, atol=1e-12)
    assert result.spine_length == pytest.approx(lengths[longest])
    assert result.chord == pytest.approx(chord_length)
    assert result.ratio == pytest.approx(np.sqrt(np.mean(distances**2)) / chord_length)


def test_ratio_equal_to_threshold_is_straight(monkeypatch):
    mask = np.zeros((50, 100), bool)
    mask[25, 10:90] = True
    config = SimpleNamespace(curvature=SimpleNamespace(crooked_threshold=0.0))
    monkeypatch.setattr(curvature_analysis, 'CFG', config)

    assert curvature_analysis.analyze_mask(mask).category == "STRAIGHT"


@pytest.mark.parametrize("pixel_count", [0, 1])
def test_empty_or_single_pixel_skeleton_rejected(pixel_count):
    mask = np.zeros((20, 20), bool)
    mask[0, :pixel_count] = True
    with pytest.raises(ValueError):
        curvature_analysis.analyze_mask(mask)
