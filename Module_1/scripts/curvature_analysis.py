from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from skimage.morphology import skeletonize

from config import load_config

# Curvature methodology (R&D, kept as-is):
#   - Tip detection: medial-axis extension (tip_detection_compare.py method 1)
#   - Spine extension + smoothing: spine_extension.py
#   - Curvature: RMS perpendicular deviation from tip-to-tip chord
from tip_detection_compare import evaluate as evaluate_chord
from tip_detection_compare import method_medial_axis_extension
from spine_extension import extract_spine
from spine_extension import _resample_uniform, _smooth_spine

CFG = load_config()


@dataclass
class CucumberMetrics:
    """Unified data container for both math and visualization."""
    category: str
    ratio: float
    rms: float
    chord: float
    straightness: float
    path: np.ndarray                           # tip-to-tip extended & smoothed spine
    skeleton_path: np.ndarray                  # skeleton centreline (pre-extension)
    endpoints: tuple[np.ndarray, np.ndarray]   # tip-to-tip chord endpoints
    tips: tuple[np.ndarray, np.ndarray]        # actual cucumber tips
    spine_length: float                        # tip-to-tip arc length along the spine (px)
    perp_distances: np.ndarray                 # cached for heatmap plotting
    full_skeleton: np.ndarray                  # cached for skeleton plotting
    mask: np.ndarray
    original_bgr: np.ndarray

    def __getitem__(self, key):
        return getattr(self, key)


def _trace_ray(start: np.ndarray, end: np.ndarray, step: float = 0.5) -> np.ndarray:
    """Build a straight-line trace from ``start`` to ``end`` at ~step px spacing.

    The trace excludes ``start`` and includes ``end``, matching the walk in
    ``method_medial_axis_extension`` (fixed tangent, constant step).
    """
    d = end - start
    dist = float(np.linalg.norm(d))
    if dist < 1e-6:
        return np.array([end])
    n = max(1, int(dist / step))
    t = np.linspace(0.0, 1.0, n + 1)[1:]  # exclude start point
    return start + t[:, None] * d


def analyze_mask(mask: np.ndarray, roi_bgr: np.ndarray | None = None) -> CucumberMetrics:
    """
    Analyzes segmented ROI mask and calculates straightness.

    Args:
        mask: Binary mask from YOLO segmentation
        roi_bgr: Optional cropped RGB/BGR image from YOLO (for visualization).
                If not provided, visualization uses grayscale reconstruction of mask.
    """

    mask = mask.astype(bool)
    if roi_bgr is None:
        original_bgr = cv2.cvtColor(mask.astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)
    else:
        original_bgr = roi_bgr

    # Full skeleton (for plotting discarded branches)
    skel = skeletonize(mask)
    if not skel.any():
        raise ValueError("Empty skeleton might be abscence of masks.")

    # Skeleton centreline (R&D: spine_extension.extract_spine).
    # Uses the R&D function directly for 100 % identical path.
    skeleton_path, _raw = extract_spine(mask)

    # Tip detection — medial-axis extension (R&D: tip_detection_compare.py method 1).
    # Walk from each skeleton endpoint along the local tangent until the mask
    # boundary, returning the last inside point.
    tip_a, tip_b = method_medial_axis_extension(skeleton_path, mask)
    tip_a = np.asarray(tip_a, np.float64)
    tip_b = np.asarray(tip_b, np.float64)
    tips = (tip_a, tip_b)

    # Build traces (straight rays from skeleton endpoints to the detected tips).
    trace_a = _trace_ray(skeleton_path[0], tip_a)
    trace_b = _trace_ray(skeleton_path[-1], tip_b)

    # Assemble the tip-to-tip raw polyline, then resample and smooth
    # (R&D: spine_extension.py pipeline).
    raw_spine = np.vstack([trace_a[::-1], skeleton_path, trace_b])
    spine = _resample_uniform(raw_spine)
    spine = _smooth_spine(spine, tip_a, tip_b)

    # Curvature via tip-to-tip chord (R&D: tip_detection_compare.evaluate).
    chord_metrics = evaluate_chord(tip_a, tip_b, spine)
    ratio = float(chord_metrics["ratio"])
    rms = float(chord_metrics["rms"])
    chord = float(chord_metrics["chord"])
    spine_length = float(chord_metrics["length"])

    # Perpendicular deviations (same tip-to-tip chord) — cached for the heatmap.
    d = tip_b - tip_a
    if chord > 1e-9:
        u = d / chord
        v = spine - tip_a
        perpendicular = v[:, 0] * u[1] - v[:, 1] * u[0]
    else:
        perpendicular = np.zeros(len(spine))

    # Classify (thresholds from config; empirically calibrated in FYP 2)
    if ratio < CFG.curvature.straight_threshold:
        category = "STRAIGHT"
    elif ratio < CFG.curvature.crooked_threshold:
        category = "SLIGHTLY_CROOKED"
    else:
        category = "CROOKED"

    results = CucumberMetrics(
        category=category, ratio=ratio, rms=rms, chord=chord,
        straightness=1.0 - ratio, path=spine, skeleton_path=skeleton_path,
        endpoints=(tip_a, tip_b), tips=tips, spine_length=spine_length,
        perp_distances=perpendicular, full_skeleton=skel,
        mask=mask, original_bgr=original_bgr
    )

    return results


def plot_step_by_step(metrics: CucumberMetrics, save_path: Path | None = None):
    """4-panel storyboard visualizing the physical analysis sequence."""
    # Imported lazily so headless/analysis-only runs don't pay for pyplot.
    # (Visualization only — analyze_mask() methodology is unchanged.)
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 4, figsize=(20, 5))

    rgb = cv2.cvtColor(metrics.original_bgr, cv2.COLOR_BGR2RGB)
    ep_a, ep_b = metrics.endpoints

    # Panel 1: Original Crop
    axes[0].imshow(rgb)
    axes[0].set_title("1. Original ROI")
    axes[0].axis("off")

    # Panel 2: Binary Mask
    axes[1].imshow(metrics.mask, cmap="gray")
    axes[1].set_title("2. Solid Mask")
    axes[1].axis("off")

    # Panel 3: Skeletonization Graph
    # Show both the skeleton path (yellow, pre-extension) and the tip-to-tip
    # spine (red, extended) so the tip detection is visually apparent — the
    # yellow line stops short of the green tips, matching the R&D plots.
    axes[2].imshow(metrics.mask, cmap="gray", alpha=0.3)
    skel_y, skel_x = np.where(metrics.full_skeleton)
    axes[2].scatter(skel_x, skel_y, c="blue", s=2, label="Discarded Branches")
    axes[2].plot(metrics.skeleton_path[:, 1], metrics.skeleton_path[:, 0],
                 "y-", linewidth=1.5, label="Skeleton Spine")
    axes[2].plot(metrics.path[:, 1], metrics.path[:, 0],
                 "r-", linewidth=2, label="Tip-to-Tip Spine")
    tip_a, tip_b = metrics.tips
    axes[2].plot([tip_a[1], tip_b[1]], [tip_a[0], tip_b[0]],
                 "go", markersize=8, label="Tips")
    axes[2].set_title("3. Skeleton Path Extraction")
    axes[2].legend(loc="lower right", fontsize=8)
    axes[2].axis("off")

    # Panel 4: RMS Deviation Analysis
    axes[3].imshow(rgb, alpha=0.6)
    axes[3].plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "--", color="gray",
                 linewidth=1.5, label="Tip-to-tip Chord")
    axes[3].plot(metrics.path[:, 1], metrics.path[:, 0],
                 "r-", linewidth=2, label="Spine")
    sc = axes[3].scatter(metrics.path[:, 1], metrics.path[:, 0],
                         c=np.abs(metrics.perp_distances), cmap="hot", s=8)
    plt.colorbar(sc, ax=axes[3], fraction=0.046, label="|deviation| (px)")
    axes[3].plot([tip_a[1], tip_b[1]], [tip_a[0], tip_b[0]],
                 "go", markersize=8, label="Tips")

    axes[3].set_title(
        f"4. Spine L={metrics.spine_length:.0f}px | RMS/L={metrics.ratio*100:.2f}%")
    axes[3].axis("off")

    # Header and layout
    fig.suptitle(
        f"Grade: {metrics.category.replace('_', ' ')} | Straightness: {metrics.straightness:.3f} "
        f"| RMS: {metrics.rms:.1f}px | Length: {metrics.spine_length:.1f}px",
        fontsize=14, fontweight="bold"
    )
    fig.tight_layout()

    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return None
    return fig


def plot_curvature_summary(
    metrics: CucumberMetrics,
    original: np.ndarray | None = None,
):
    """Single-panel figure: RMS deviation heatmap over the cucumber crop.

    Returns the Figure; caller is responsible for closing it.
    """
    import matplotlib.pyplot as plt

    src = original if original is not None else metrics.original_bgr
    rgb = cv2.cvtColor(src, cv2.COLOR_BGR2RGB)
    ep_a, ep_b = metrics.endpoints

    fig, ax = plt.subplots(figsize=(4, 4))
    ax.imshow(rgb, alpha=0.6)
    ax.plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "--", color="gray",
            linewidth=1.5, label="Tip-to-tip Chord")
    ax.plot(metrics.path[:, 1], metrics.path[:, 0], "r-", linewidth=2, label="Spine")
    sc = ax.scatter(
        metrics.path[:, 1], metrics.path[:, 0],
        c=np.abs(metrics.perp_distances), cmap="hot", s=8,
    )
    plt.colorbar(sc, ax=ax, fraction=0.046, label="|deviation| (px)")
    tip_a, tip_b = metrics.tips
    ax.plot([tip_a[1], tip_b[1]], [tip_a[0], tip_b[0]], "go", markersize=8, label="Tips")
    ax.set_title(
        f"{metrics.category.replace('_', ' ')}  L={metrics.spine_length:.0f}px  "
        f"RMS/L={metrics.ratio * 100:.2f}%")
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
                fig = plot_step_by_step(result)
                plt.show()
                plt.close(fig)
            except Exception as e:
                print(f"  Skipped {p.name}: {e}")
