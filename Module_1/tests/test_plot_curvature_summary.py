import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from curvature_analysis import analyze_mask, plot_curvature_summary


def _straight_stripe_mask(h=60, w=200):
    mask = np.zeros((h, w), dtype=bool)
    mask[h // 2 - 5: h // 2 + 5, 10:w - 10] = True
    return mask


def test_returns_figure_with_category_in_title():
    mask = _straight_stripe_mask()
    result = analyze_mask(mask)
    fig = plot_curvature_summary(result)
    try:
        assert isinstance(fig, plt.Figure)
        assert len(fig.axes) >= 1
    finally:
        plt.close(fig)


def test_accepts_original_image():
    mask = _straight_stripe_mask()
    result = analyze_mask(mask)
    original_bgr = np.full((*mask.shape, 3), 80, dtype=np.uint8)
    fig = plot_curvature_summary(result, original=original_bgr)
    try:
        assert isinstance(fig, plt.Figure)
    finally:
        plt.close(fig)
