import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

from color_analysis import grade_cucumber, plot_color_summary


def _make_bgra(color_bgr, shape=(60, 60)):
    img = np.zeros((*shape, 4), dtype=np.uint8)
    img[..., :3] = color_bgr
    img[..., 3] = 255
    return img


def test_returns_figure_with_one_axes_for_green_cucumber():
    crop = _make_bgra((50, 150, 30))
    result = grade_cucumber(crop)
    fig = plot_color_summary(crop, result)
    try:
        assert isinstance(fig, plt.Figure)
        assert len(fig.axes) == 1
    finally:
        plt.close(fig)


def test_rejects_non_bgra_input():
    bgr_only = np.zeros((10, 10, 3), dtype=np.uint8)
    dummy_result = {
        "grade": "B",
        "green_pct": 0.0, "yellow_pct": 0.0,
        "unreliable_pct": 0.0,
    }
    with pytest.raises(ValueError):
        plot_color_summary(bgr_only, dummy_result)


def test_handles_empty_mask():
    crop = np.zeros((20, 20, 4), dtype=np.uint8)
    result = grade_cucumber(crop)
    fig = plot_color_summary(crop, result)
    try:
        assert isinstance(fig, plt.Figure)
    finally:
        plt.close(fig)
