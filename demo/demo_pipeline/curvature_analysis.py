"""Measure curvature as RMS deviation from the longest skeleton path's chord."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from skan import Skeleton
from skimage.morphology import skeletonize

from .config import load_config

CFG = load_config()


@dataclass
class CucumberMetrics:
    """Unified data container for both math and visualization."""
    category: str
    ratio: float
    rms: float
    chord: float
    straightness: float
    path: np.ndarray                           # selected skeleton path
    skeleton_path: np.ndarray                  # selected skeleton path
    endpoints: tuple[np.ndarray, np.ndarray]   # chord endpoints
    tips: tuple[np.ndarray, np.ndarray]        # compatibility alias for endpoints
    spine_length: float                        # skeleton path length (px)
    perp_distances: np.ndarray                 # cached for heatmap plotting
    full_skeleton: np.ndarray                  # cached for skeleton plotting
    mask: np.ndarray
    original_bgr: np.ndarray

    def __getitem__(self, key):
        return getattr(self, key)


def analyze_mask(mask: np.ndarray, roi_bgr: np.ndarray | None = None) -> CucumberMetrics:
    """Score the longest Skan path from a segmented ROI mask."""
    mask = mask.astype(bool)
    skeleton = skeletonize(mask)
    if np.count_nonzero(skeleton) < 2:
        raise ValueError("Curvature requires a skeleton with at least two pixels")

    graph = Skeleton(skeleton.astype(np.uint8))
    lengths = graph.path_lengths()
    if not len(lengths):
        raise ValueError("Skeleton contains no connected path")
    longest = int(np.argmax(lengths))
    path = graph.path_coordinates(longest).astype(np.float64)

    start, end = path[0], path[-1]
    chord_vector = end - start
    chord = float(np.linalg.norm(chord_vector))
    if chord == 0.0:
        raise ValueError("The longest skeleton path has coincident endpoints")

    offsets = path - start
    perpendicular = (
        offsets[:, 0] * chord_vector[1] - offsets[:, 1] * chord_vector[0]
    ) / chord
    rms = float(np.sqrt(np.mean(perpendicular ** 2)))
    ratio = rms / chord
    if ratio < CFG.curvature.straight_threshold:
        category = "STRAIGHT"
    elif ratio < CFG.curvature.crooked_threshold:
        category = "SLIGHTLY_CROOKED"
    else:
        category = "CROOKED"

    if roi_bgr is None:
        roi_bgr = cv2.cvtColor(mask.astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)
    endpoints = (start, end)
    return CucumberMetrics(
        category=category, ratio=ratio, rms=rms, chord=chord,
        straightness=1.0 - ratio, path=path, skeleton_path=path,
        endpoints=endpoints, tips=endpoints, spine_length=float(lengths[longest]),
        perp_distances=perpendicular, full_skeleton=skeleton,
        mask=mask, original_bgr=roi_bgr,
    )


def plot_curvature_summary(
    metrics: CucumberMetrics,
    original: np.ndarray | None = None,
):
    """Single-panel figure: RMS deviation heatmap over the cucumber crop.

    Returns the Figure; caller is responsible for closing it.
    """
    import matplotlib.pyplot as plt

    source_image = original if original is not None else metrics.original_bgr
    rgb = cv2.cvtColor(source_image, cv2.COLOR_BGR2RGB)
    start, end = metrics.endpoints

    fig, ax = plt.subplots(figsize=(4, 4))
    ax.imshow(rgb, alpha=0.6)
    ax.plot([start[1], end[1]], [start[0], end[0]], "--", color="gray",
            linewidth=1.5, label="Skeleton chord")
    ax.plot(metrics.path[:, 1], metrics.path[:, 0], "r-", linewidth=2, label="Spine")
    heatmap = ax.scatter(
        metrics.path[:, 1], metrics.path[:, 0],
        c=np.abs(metrics.perp_distances), cmap="hot", s=8,
    )
    plt.colorbar(heatmap, ax=ax, fraction=0.046, label="|deviation| (px)")
    ax.plot([start[1], end[1]], [start[0], end[0]], "go", markersize=8, label="Endpoints")
    ax.set_title(
        f"{metrics.category.replace('_', ' ')}  L={metrics.spine_length:.0f}px  "
        f"RMS/chord={metrics.ratio * 100:.2f}%")
    ax.axis("off")
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    import sys

    import matplotlib.pyplot as plt

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/rois")

    if target.is_dir():
        for p in sorted(target.glob("*.png")):
            print(f"Processing: {p.name}")
            try:
                roi = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
                if roi.ndim == 3 and roi.shape[2] == 4:
                    mask = roi[:, :, 3] > 127
                    roi_bgr = roi[:, :, :3]
                else:
                    mask = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) > 127
                    roi_bgr = roi
                result = analyze_mask(mask, roi_bgr)
                fig = plot_curvature_summary(result)
                plt.show()
                plt.close(fig)
            except Exception as e:
                print(f"  Skipped {p.name}: {e}")
