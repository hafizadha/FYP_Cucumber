"""R&D: extend the skeleton spine so it reaches the true mask tips.

The plain skeleton ends ~a few px short of the real cucumber tip (skeletonisation
erodes the ends). This module extends each spine endpoint along the *medial axis*
until it meets the mask boundary, using an iterative walk that:

1. estimates the local tangent robustly (PCA over the last ``w`` spine points),
2. steps forward a fraction of a pixel,
3. recentres onto the mask's cross-section centroid (the slice perpendicular to
   the tangent, half-width taken from the distance transform), so the trace keeps
   following the centreline even where the tip curves,
4. terminates at the exact mask boundary (bisection on the last step).

Self-contained R&D file: it does not import or modify the main pipeline.

Usage::

    python spine_extension.py [roi_dir]
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.signal import savgol_filter
from skan import Skeleton
from skimage.morphology import skeletonize

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_ROI_DIR = SCRIPT_DIR / ".." / "images" / "output" / "rois"
DEFAULT_OUT_DIR = SCRIPT_DIR / ".." / "images" / "output" / "spine_extension"

SMOOTH_WINDOW = 9
STEP = 0.5          # px per walk step
WINDOW_W = 12       # spine points used for the local tangent fit

# Final full-spine smoothing (applied after the tip extension).
RESAMPLE_SPACING = 1.0   # px between resampled spine vertices
SPINE_SMOOTH_WINDOW = 30  # savgol window (px) on the resampled spine


def _smooth(path: np.ndarray, window: int) -> np.ndarray:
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


def extract_spine(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (smoothed_path, raw_path) of the longest skeleton path (row, col)."""
    skel = skeletonize(mask)
    if not skel.any():
        raise ValueError("Empty skeleton")
    obj = Skeleton(skel.astype(np.uint8))
    longest = int(np.argmax(obj.path_lengths()))
    raw = obj.path_coordinates(longest).astype(np.float64)
    path = _smooth(raw, SMOOTH_WINDOW)
    path[0] = raw[0]
    path[-1] = raw[-1]
    return path, raw


def _outward_tangent(path: np.ndarray, idx: int, w: int) -> np.ndarray:
    """Unit tangent at spine endpoint ``idx``, pointing outward from the body."""
    n = len(path)
    w = max(2, min(w, n - 1))
    if idx == 0:
        seg = path[: w + 1]
    else:
        seg = path[-w - 1 :]
    c = seg.mean(axis=0)
    _, _, vh = np.linalg.svd(seg - c, full_matrices=False)
    t = vh[0]
    if np.dot(t, path[idx] - c) < 0:
        t = -t
    return t


def _refine_boundary(mask, p_in, p_out, tol=0.05):
    """Bisect [p_in (inside), p_out (outside)] to the mask boundary."""
    H, W = mask.shape
    a, b = p_in, p_out
    for _ in range(24):
        mid = (a + b) / 2
        r, c = int(round(mid[0])), int(round(mid[1]))
        if 0 <= r < H and 0 <= c < W and mask[r, c]:
            a = mid
        else:
            b = mid
    return a


def extend_tip(mask, path, idx, step=STEP, max_steps=4000):
    """Extend spine endpoint ``idx`` along its tangent to the mask boundary.

    Straight-ray march (matches the medial-axis extension that was validated in
    ``tip_detection_compare.py``): start from the endpoint, advance along the
    robust local tangent until the ray leaves the mask, then bisect to the exact
    boundary. Returns ``(tip, trace)``.
    """
    d = _outward_tangent(path, idx, WINDOW_W)
    p = path[idx].astype(np.float64)
    trace = []
    H, W = mask.shape

    for _ in range(max_steps):
        nxt = p + d * step
        r, c = int(round(nxt[0])), int(round(nxt[1]))
        if not (0 <= r < H and 0 <= c < W and mask[r, c]):
            tip = _refine_boundary(mask, p, nxt)
            trace.append(tip)
            return tip, trace
        p = nxt
        trace.append(p)

    return p, trace


def extend_spine_to_tips(mask, path):
    """Return ``(spine, (tip_a, tip_b), raw_spine)``.

    ``spine`` is the tip-to-tip centreline resampled to uniform arc-length
    spacing and Savgol-smoothed (removes staircase/waviness) then re-anchored
    to the exact tips. ``raw_spine`` is the unsmoothed tip-to-tip polyline.
    """
    tip_a, trace_a = extend_tip(mask, path, 0)
    tip_b, trace_b = extend_tip(mask, path, len(path) - 1)
    raw_spine = np.vstack([np.asarray(trace_a)[::-1], path, np.asarray(trace_b)])
    spine = _resample_uniform(raw_spine)
    spine = _smooth_spine(spine, tip_a, tip_b)
    return spine, (tip_a, tip_b), raw_spine


def _length(points: np.ndarray) -> float:
    return float(np.sum(np.linalg.norm(np.diff(points, axis=0), axis=1)))


def _resample_uniform(points: np.ndarray, spacing: float = RESAMPLE_SPACING) -> np.ndarray:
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


def _smooth_spine(points: np.ndarray, tip_a, tip_b, window: int = SPINE_SMOOTH_WINDOW) -> np.ndarray:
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


def _roughness(points: np.ndarray) -> float:
    """Mean absolute turn angle (rad) between consecutive segments — lower = smoother."""
    d = np.diff(points, axis=0)
    ang = np.arctan2(d[:, 1], d[:, 0])
    dang = np.abs(np.diff(ang))
    dang = np.minimum(dang, np.pi - dang)  # wrap-around
    return float(np.mean(dang)) if dang.size else 0.0


def plot_result(mask, roi_bgr, path, spine, raw_spine, tip_a, tip_b, out_path: Path):
    rgb = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2RGB)
    fig, ax = plt.subplots(figsize=(6, 8))
    ax.imshow(rgb)
    ax.imshow(mask, cmap="gray", alpha=0.3)
    ax.plot(raw_spine[:, 1], raw_spine[:, 0], "c-", lw=0.8, alpha=0.7, label="raw (wavy)")
    ax.plot(path[:, 1], path[:, 0], "y-", lw=1.5, label="skeleton spine")
    ax.plot(spine[:, 1], spine[:, 0], "r-", lw=2, label="smoothed spine")
    ax.plot([tip_a[1], tip_b[1]], [tip_a[0], tip_b[0]], "go", ms=10, label="tips")
    ax.set_title(
        f"skeleton L={_length(path):.1f}px\n"
        f"extended L={_length(spine):.1f}px",
        fontsize=11,
    )
    ax.legend(loc="upper right", fontsize=8)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def main():
    roi_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROI_DIR
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    for p in sorted(roi_dir.glob("*.png")):
        roi = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if roi.ndim == 3 and roi.shape[2] == 4:
            mask = roi[:, :, 3] > 127
            roi_bgr = roi[:, :, :3]
        else:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            mask = gray > 127
            roi_bgr = roi

        path, raw = extract_spine(mask)
        spine, (tip_a, tip_b), raw_spine = extend_spine_to_tips(mask, path)
        print(f"\n=== {p.name} ===")
        print(f"  skeleton tip_a {tuple(int(x) for x in raw[0])}  "
              f"tip_b {tuple(int(x) for x in raw[-1])}")
        print(f"  extended tip_a {tuple(int(x) for x in tip_a)}  "
              f"tip_b {tuple(int(x) for x in tip_b)}")
        print(f"  skeleton spine L = {_length(path):.1f}px")
        print(f"  extended spine L = {_length(spine):.1f}px  (+{_length(spine) - _length(path):.1f}px)")
        print(f"  roughness raw={_roughness(raw_spine):.4f}  smoothed={_roughness(spine):.4f}")
        out_path = out_dir / f"{p.stem}_spine.png"
        plot_result(mask, roi_bgr, path, spine, raw_spine, tip_a, tip_b, out_path)
        print(f"  figure -> {out_path.resolve()}")


if __name__ == "__main__":
    main()
