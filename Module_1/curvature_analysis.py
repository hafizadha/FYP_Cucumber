"""
Cucumber straightness analysis via chord-based RMS deviation.
Designed for automated grading and pick-and-place data tracking.
"""

from dataclasses import dataclass
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
from skan import Skeleton
from skimage.morphology import skeletonize


@dataclass
class CucumberMetrics:
    """Unified data container for both math and visualization."""
    category: str
    ratio: float
    rms: float
    chord: float
    straightness: float
    path: np.ndarray
    endpoints: tuple[np.ndarray, np.ndarray]
    perp_distances: np.ndarray  # Cached for heatmap plotting
    full_skeleton: np.ndarray   # Cached for skeleton plotting
    mask: np.ndarray
    original_bgr: np.ndarray

    def __getitem__(self, key):
        return getattr(self, key)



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


    # Skimage skeletonize (Thin to 1-pixel width morphology)
    skel = skeletonize(mask)
    if not skel.any():
        raise ValueError("Empty skeleton might be abscence of masks.")

    # Extract Longest Path (can ignore surface bumps)
    skelObj = Skeleton(skel.astype(np.uint8))
    longestPath = int(np.argmax(skelObj.path_lengths()))
    path = skelObj.path_coordinates(longestPath)

    # Get skeleton endpoints and calculate chord
    a = path[0].astype(np.float64)
    b = path[-1].astype(np.float64)
    ba = b - a 
    chord = float(np.linalg.norm(ba)) # Euclidean distance 

    # RMS Deviation with cross product
    pa = path.astype(np.float64) - a 
    perpendicular = np.cross(pa, ba) / chord
    rms = float(np.sqrt(np.mean(perpendicular ** 2)))

    # Normalized curvature metric (0=straight, higher=more crooked)
    ratio = rms / chord 


    # 6. Classify (Non-calibrated thresholds)
    if ratio < 0.03:
        category = "STRAIGHT"
    elif ratio < 0.15:
        category = "SLIGHTLY CROOKED"
    else:
        category = "CROOKED"


    results = CucumberMetrics(
        category=category, ratio=ratio, rms=rms, chord=chord,
        straightness=1.0 - ratio, path=path,
        endpoints=(a, b), perp_distances=perpendicular, full_skeleton=skel,
        mask=mask, original_bgr=original_bgr
    )

    return results


def plot_step_by_step(metrics: CucumberMetrics, save_path: Path | None = None) -> plt.Figure | None:
    """4-panel storyboard visualizing the physical analysis sequence."""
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
    axes[2].imshow(metrics.mask, cmap="gray", alpha=0.3)
    # Plot all branches in blue, then overlay the main path in red
    skel_y, skel_x = np.where(metrics.full_skeleton)
    axes[2].scatter(skel_x, skel_y, c="blue", s=2, label="Discarded Branches")
    axes[2].plot(metrics.path[:, 1], metrics.path[:, 0], "r-", linewidth=2, label="Topological Path")
    axes[2].set_title("3. Skeleton Path Extraction")
    axes[2].legend(loc="lower right", fontsize=8)
    axes[2].axis("off")

    # Panel 4: RMS Deviation Analysis
    axes[3].imshow(rgb, alpha=0.6)
    # Chord line
    axes[3].plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "r-", linewidth=2, label="Chord")
    # Heatmap of deviation
    sc = axes[3].scatter(metrics.path[:, 1], metrics.path[:, 0], 
                         c=np.abs(metrics.perp_distances), cmap="hot", s=8)
    plt.colorbar(sc, ax=axes[3], fraction=0.046, label="|deviation| (px)")
    # Endpoints
    axes[3].plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "go", markersize=6)
    
    axes[3].set_title(f"4. RMS Math (RMS/L={metrics.ratio*100:.2f}%)")
    axes[3].axis("off")

    # Header and layout
    fig.suptitle(
        f"Grade: {metrics.category} | Straightness: {metrics.straightness:.3f} | RMS: {metrics.rms:.1f}px", 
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
) -> plt.Figure:
    """Single-panel figure: RMS deviation heatmap over the cucumber crop.

    Returns the Figure; caller is responsible for closing it.
    """
    src = original if original is not None else metrics.original_bgr
    rgb = cv2.cvtColor(src, cv2.COLOR_BGR2RGB)
    ep_a, ep_b = metrics.endpoints

    fig, ax = plt.subplots(figsize=(4, 4))
    ax.imshow(rgb, alpha=0.6)
    ax.plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "r-", linewidth=2, label="Chord")
    sc = ax.scatter(
        metrics.path[:, 1], metrics.path[:, 0],
        c=np.abs(metrics.perp_distances), cmap="hot", s=8,
    )
    plt.colorbar(sc, ax=ax, fraction=0.046, label="|deviation| (px)")
    ax.plot([ep_a[1], ep_b[1]], [ep_a[0], ep_b[0]], "go", markersize=6)
    ax.set_title(f"{metrics.category}  RMS/L={metrics.ratio * 100:.2f}%")
    ax.axis("off")
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    import sys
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