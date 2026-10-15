"""Curvature analysis — spine extraction, tip detection and curvature scoring.

Single-module pipeline for the cucumber curvature criterion:

1. Skeletonise the mask and take the longest skeleton path (``skan``).
2. Savitzky–Golay smooth the path, snapping its ends back to the raw skeleton
   endpoints.
3. Detect the true tips by medial-axis extension: march each skeleton endpoint
   outward along its local tangent until it leaves the mask, taking the last
   inside point.
4. Build the tip-to-tip spine (ray trace → skeleton path → ray trace), resample
   to uniform arc-length spacing, and re-smooth, re-anchoring the ends to the
   exact tips.
5. Score curvature as the RMS perpendicular deviation of the spine from the
   tip-to-tip chord, normalised by chord length (``ratio = rms / chord``).

Categories (thresholds from ``config.yaml``)::

    STRAIGHT          ratio < straight_threshold
    SLIGHTLY_CROOKED  straight_threshold <= ratio < crooked_threshold
    CROOKED           ratio >= crooked_threshold
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import savgol_filter
from skan import Skeleton
from skimage.morphology import skeletonize

from config import load_config

CFG = load_config()

# Spine geometry constants (pipeline-tuned).
SMOOTH_WINDOW = 9          # skeleton-path smoothing window (px)
RESAMPLE_SPACING = 1.0     # px between resampled spine vertices
SPINE_SMOOTH_WINDOW = 30   # savgol window (px) on the resampled spine
EXT_STEP = 0.5             # medial-axis extension walk step (px)
EXT_REF = 6                # skeleton point used to estimate the endpoint tangent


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


def _savgol_smooth(path: np.ndarray, window: int) -> np.ndarray:
    """Savitzky–Golay smooth a (n, 2) polyline per-coordinate (order 2)."""
    n = len(path)
    if window <= 0 or n < 5:
        return path.astype(np.float64)
    if window % 2 == 0:
        window -= 1
    window = min(window, n - (1 if n % 2 == 0 else 0))
    if window < 3:
        return path.astype(np.float64)
    smooth = np.empty_like(path, dtype=np.float64)
    smooth[:, 0] = savgol_filter(path[:, 0].astype(np.float64), window, 2)
    smooth[:, 1] = savgol_filter(path[:, 1].astype(np.float64), window, 2)
    return smooth


def _extract_spine(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(smoothed_path, raw_path)`` of the longest skeleton path.

    Coordinates are ``(row, col)``. The smoothed path is snapped to the raw
    skeleton endpoints so it runs tip to tip (skeleton-level tips).
    """
    skel = skeletonize(mask)
    if not skel.any():
        raise ValueError("Empty skeleton")
    obj = Skeleton(skel.astype(np.uint8))
    longest = int(np.argmax(obj.path_lengths()))
    raw = obj.path_coordinates(longest).astype(np.float64)
    path = _savgol_smooth(raw, SMOOTH_WINDOW)
    path[0] = raw[0]
    path[-1] = raw[-1]
    return path, raw


def _resample_uniform(
    points: np.ndarray, spacing: float = RESAMPLE_SPACING
) -> np.ndarray:
    """Resample a polyline to ~uniform arc-length spacing (endpoints preserved)."""
    seg = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    total = float(cum[-1])
    if total <= 0:
        return points
    n = max(2, int(round(total / spacing)) + 1)
    t = np.linspace(0.0, total, n)
    return np.column_stack(
        [np.interp(t, cum, points[:, 0]), np.interp(t, cum, points[:, 1])]
    )


def _smooth_spine(
    points: np.ndarray,
    tip_a,
    tip_b,
    window: int = SPINE_SMOOTH_WINDOW,
) -> np.ndarray:
    """Savgol-smooth a resampled spine and re-anchor it to the exact tips."""
    n = len(points)
    if window % 2 == 0:
        window -= 1
    window = min(window, n - (1 if n % 2 == 0 else 0))
    if n < 5 or window < 3:
        return points
    out = np.empty_like(points, dtype=np.float64)
    out[:, 0] = savgol_filter(points[:, 0].astype(np.float64), window, 2)
    out[:, 1] = savgol_filter(points[:, 1].astype(np.float64), window, 2)
    out[0] = np.asarray(tip_a, np.float64)
    out[-1] = np.asarray(tip_b, np.float64)
    return out


def _trace_ray(start: np.ndarray, end: np.ndarray, step: float = EXT_STEP) -> np.ndarray:
    """Build a straight-line trace from ``start`` to ``end`` at ~step px spacing.

    The trace excludes ``start`` and includes ``end`` (fixed tangent, constant
    step), matching the medial-axis extension walk.
    """
    d = end - start
    dist = float(np.linalg.norm(d))
    if dist < 1e-6:
        return np.array([end])
    n = max(1, int(dist / step))
    t = np.linspace(0.0, 1.0, n + 1)[1:]  # exclude start point
    return start + t[:, None] * d


def _medial_axis_extension(path: np.ndarray, mask: np.ndarray, k: int = EXT_REF):
    """Extend each skeleton endpoint along its local tangent to the mask boundary.

    Returns ``(tip_a, tip_b)`` in ``(row, col)`` — the last in-mask point on each
    straight ray from the endpoint toward the tangent estimated over the first/last
    ``k`` skeleton points.
    """
    def extend(idx):
        end = path[idx]
        ref = path[k] if idx == 0 else path[-1 - k]
        d = end - ref
        nrm = np.linalg.norm(d)
        if nrm < 1e-9:
            return end
        d = d / nrm
        p = end.astype(np.float64)
        step = EXT_STEP
        for _ in range(int(1e4)):
            nxt = p + d * step
            r, c = int(round(nxt[0])), int(round(nxt[1]))
            if r < 0 or c < 0 or r >= mask.shape[0] or c >= mask.shape[1]:
                break
            if not mask[r, c]:
                break
            p = nxt
        return p

    return extend(0), extend(len(path) - 1)


def _evaluate_chord(tip_a, tip_b, path: np.ndarray) -> dict:
    """Score curvature of ``path`` against the tip-to-tip chord.

    Returns ``chord``, ``rms`` (perpendicular deviation), ``ratio`` (rms/chord)
    and ``length`` (re-anchored spine arc length).
    """
    tip_a = np.asarray(tip_a, np.float64)
    tip_b = np.asarray(tip_b, np.float64)
    d = tip_b - tip_a
    chord = float(np.linalg.norm(d))
    if chord < 1e-9:
        return {"chord": 0.0, "rms": 0.0, "ratio": 0.0, "length": 0.0}
    u = d / chord
    v = path - tip_a
    perp = v[:, 0] * u[1] - v[:, 1] * u[0]
    rms = float(np.sqrt(np.mean(perp ** 2)))
    ratio = rms / chord
    sp = path.copy()
    # Assign tips to the nearest spine end so the re-anchored spine is ordered
    # end-to-end (avoids a criss-cross path that would inflate the arc length).
    if np.linalg.norm(tip_a - sp[0]) + np.linalg.norm(tip_b - sp[-1]) <= (
        np.linalg.norm(tip_b - sp[0]) + np.linalg.norm(tip_a - sp[-1])
    ):
        sp[0], sp[-1] = tip_a, tip_b
    else:
        sp[0], sp[-1] = tip_b, tip_a
    length = float(np.sum(np.linalg.norm(np.diff(sp, axis=0), axis=1)))
    return {"chord": chord, "rms": rms, "ratio": ratio, "length": length}


def analyze_mask(mask: np.ndarray, roi_bgr: np.ndarray | None = None) -> CucumberMetrics:
    """Analyze a segmented ROI mask and calculate straightness.

    Args:
        mask: Binary mask from YOLO segmentation.
        roi_bgr: Optional cropped BGR image from YOLO (for visualization).
                 If not provided, visualization uses a grayscale reconstruction
                 of the mask.
    """
    mask = mask.astype(bool)
    if roi_bgr is None:
        original_bgr = cv2.cvtColor(mask.astype(np.uint8) * 255, cv2.COLOR_GRAY2BGR)
    else:
        original_bgr = roi_bgr

    # Full skeleton (for plotting discarded branches).
    skel = skeletonize(mask)
    if not skel.any():
        raise ValueError("Empty skeleton might be abscence of masks.")

    # Skeleton centreline (longest path, smoothed).
    skeleton_path, _raw = _extract_spine(mask)

    # Tip detection — medial-axis extension: walk from each skeleton endpoint
    # along the local tangent until the mask boundary, returning the last inside
    # point.
    tip_a, tip_b = _medial_axis_extension(skeleton_path, mask)
    tip_a = np.asarray(tip_a, np.float64)
    tip_b = np.asarray(tip_b, np.float64)
    tips = (tip_a, tip_b)

    # Build traces (straight rays from skeleton endpoints to the detected tips).
    trace_a = _trace_ray(skeleton_path[0], tip_a)
    trace_b = _trace_ray(skeleton_path[-1], tip_b)

    # Assemble the tip-to-tip raw polyline, then resample and smooth.
    raw_spine = np.vstack([trace_a[::-1], skeleton_path, trace_b])
    spine = _resample_uniform(raw_spine)
    spine = _smooth_spine(spine, tip_a, tip_b)

    # Curvature via tip-to-tip chord.
    chord_metrics = _evaluate_chord(tip_a, tip_b, spine)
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

    # Classify (thresholds from config).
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
        mask=mask, original_bgr=original_bgr,
    )

    return results


def plot_step_by_step(metrics: CucumberMetrics, save_path: Path | None = None):
    """4-panel storyboard visualizing the physical analysis sequence."""
    # Imported lazily so headless/analysis-only runs don't pay for pyplot.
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

    fig.suptitle(
        f"Grade: {metrics.category.replace('_', ' ')} | Straightness: {metrics.straightness:.3f} "
        f"| RMS: {metrics.rms:.1f}px | Length: {metrics.spine_length:.1f}px",
        fontsize=14, fontweight="bold",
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
