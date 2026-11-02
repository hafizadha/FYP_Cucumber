"""Curvature analysis — spine extraction, tip detection and curvature scoring.

Single-module pipeline for the cucumber curvature criterion:

1. Skeletonise the mask and take the longest end-to-end graph path (``skan``
   + SciPy), including paths that cross skeleton junctions.
2. Fit a local tangent at each endpoint (OpenCV), then extend it until the
   first mask boundary. Skeleton endpoints alone stop short of rounded tips.
3. Build the tip-to-tip spine from the skeleton path, resample to uniform
   arc-length spacing, and re-smooth, re-anchoring the ends to the exact tips.
4. Score curvature as the RMS perpendicular deviation of the spine from the
   tip-to-tip chord, normalised by chord length (``ratio = rms / chord``).

Categories (thresholds from ``config.yaml``)::

    STRAIGHT  ratio < crooked_threshold
    CROOKED   ratio >= crooked_threshold
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.sparse.csgraph import dijkstra
from skan import Skeleton
from skimage.morphology import skeletonize

from config import load_config

CFG = load_config()

# Spine geometry constants (pipeline-tuned).
SMOOTH_WINDOW = 9          # skeleton-path smoothing window (px)
RESAMPLE_SPACING = 1.0     # px between resampled spine vertices
SPINE_SMOOTH_WINDOW = 30   # moving-average window (px) on the resampled spine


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


def _moving_average(path: np.ndarray, window: int) -> np.ndarray:
    """Box-filter smooth a (n, 2) polyline with a single library call."""
    n = len(path)
    if window <= 1 or n < 3:
        return path.astype(np.float64)
    return uniform_filter1d(path.astype(np.float64), min(window, n), axis=0, mode="nearest")


def _extract_spine(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Find the full skeleton path between the two most distant endpoints."""
    skeleton = skeletonize(mask)
    if not skeleton.any():
        raise ValueError("Empty skeleton")

    skeleton_graph = Skeleton(skeleton.astype(np.uint8))
    # An endpoint has only one neighbouring skeleton pixel.
    endpoints = np.flatnonzero(skeleton_graph.degrees == 1)
    if len(endpoints) < 2:
        raise ValueError("Skeleton has fewer than two endpoints")

    # SciPy finds the distances along the skeleton, including its junctions.
    distances, previous = dijkstra(
        skeleton_graph.graph, directed=False,
        indices=endpoints, return_predecessors=True,
    )
    # Each row of distances starts from one endpoint. Pick the farthest pair.
    longest_distance = 0.0
    start_index = None
    end_node = None
    for i in range(len(endpoints)):
        for node in endpoints:
            distance = distances[i, node]
            if np.isfinite(distance) and distance > longest_distance:
                longest_distance = distance
                start_index = i
                end_node = int(node)

    if start_index is None:
        raise ValueError("No connected skeleton endpoints")

    # Trace the selected path backwards, then put it in start-to-end order.
    path_nodes = [end_node]
    current_node = end_node
    start_node = endpoints[start_index]
    while current_node != start_node:
        current_node = int(previous[start_index, current_node])
        path_nodes.append(current_node)
    path_nodes.reverse()

    raw_path = skeleton_graph.coordinates[path_nodes].astype(np.float64)
    smooth_path = _moving_average(raw_path, SMOOTH_WINDOW)
    smooth_path[0] = raw_path[0]
    smooth_path[-1] = raw_path[-1]
    return smooth_path, raw_path


def _extend_tip(mask: np.ndarray, path: np.ndarray) -> np.ndarray:
    """Fit a direction near the first endpoint and follow it to the mask edge.

    Points use (row, column), so reverse the path to extend the other end.
    """
    # Padding makes the image border count as background too.
    padded_mask = np.pad(mask.astype(np.uint8), 1)
    distance_to_edge = cv2.distanceTransform(padded_mask, cv2.DIST_L2, 5)
    distance_to_edge = distance_to_edge[1:-1, 1:-1]
    row, col = np.rint(path[0]).astype(int)

    # Use about one cucumber width to estimate the direction near this end.
    fit_length = max(8.0, 2.0 * float(distance_to_edge[row, col]))
    point_count = 2
    path_length = np.linalg.norm(path[1] - path[0])
    while point_count < len(path) and path_length < fit_length:
        path_length += np.linalg.norm(path[point_count] - path[point_count - 1])
        point_count += 1
    end_points = path[:point_count].astype(np.float32)

    fitted_line = cv2.fitLine(end_points, cv2.DIST_L2, 0, 0.01, 0.01)
    # The first two values describe the line's direction.
    direction = fitted_line[:2].reshape(2).astype(np.float64)
    outward_direction = end_points[0] - end_points[-1]
    if np.dot(direction, outward_direction) < 0:
        direction = -direction

    # Move half a pixel at a time. Stop at the first background pixel so the
    # extension cannot cross a gap and reach another part of a bent cucumber.
    height, width = mask.shape
    max_distance = np.hypot(height, width) + 1.0
    tip = np.rint(path[0]).astype(np.float64)
    for distance in np.arange(0.0, max_distance, 0.5):
        point = path[0] + distance * direction
        row, col = np.rint(point).astype(int)
        if row < 0 or row >= height or col < 0 or col >= width:
            break
        if not mask[row, col]:
            break
        tip = np.array([row, col], dtype=np.float64)

    return tip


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
    """Moving-average smooth a resampled spine and re-anchor it to the exact tips."""
    out = _moving_average(points, window)
    out = out.copy()
    out[0] = np.asarray(tip_a, np.float64)
    out[-1] = np.asarray(tip_b, np.float64)
    return out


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

    # Extend both skeleton ends along their local tangent to the mask edge.
    skeleton_path, _ = _extract_spine(mask)
    tip_a = _extend_tip(mask, skeleton_path)
    tip_b = _extend_tip(mask, skeleton_path[::-1])
    tips = (tip_a, tip_b)

    # Resample the skeleton centreline to uniform arc length, then smooth.
    spine = _resample_uniform(np.vstack([tip_a, skeleton_path, tip_b]))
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
    if ratio < CFG.curvature.crooked_threshold:
        category = "STRAIGHT"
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
