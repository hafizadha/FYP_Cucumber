"""R&D harness: compare tip-to-tip detection methods on binary cucumber masks.

Self-contained (does not import or modify the main pipeline). For each ROI it
computes the cucumber spine once, then estimates the two *true* tip endpoints
using several independent techniques, and reports curvature measured as the RMS
perpendicular deviation of the spine from the tip-to-tip chord.

Methods
-------
0. skeleton_endpoints  : degree-1 skeleton ends (current pipeline behaviour)
1. medial_axis_extension: skeleton ends extended outward along their tangent
                          until they hit the mask boundary
2. max_feret           : farthest pair of convex-hull points (caliper diameter)
3. obb                 : short-side midpoints of the oriented bounding box
4. pca_fullmask        : two most extreme mask pixels along the principal axis
5. ellipse             : major-axis endpoints of the fitted ellipse

Usage::

    python tip_detection_compare.py [roi_dir]

Defaults to ../images/output/rois and writes figures to
../images/output/tip_comparison.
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
DEFAULT_OUT_DIR = SCRIPT_DIR / ".." / "images" / "output" / "tip_comparison"

# Curvature thresholds (mirror Module_1/config.yaml so the R&D is self-contained).
STRAIGHT_THRESHOLD = 0.03
CROOKED_THRESHOLD = 0.15
SMOOTH_WINDOW = 9


# --------------------------------------------------------------------------- #
# Spine extraction (shared by all methods)
# --------------------------------------------------------------------------- #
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
    """Return (smoothed_path, raw_path) for the longest skeleton path.

    Coordinates are (row, col). The smoothed path is snapped to the raw
    skeleton endpoints so it runs tip to tip (skeleton-level tips).
    """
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


# --------------------------------------------------------------------------- #
# Tip detection methods (each returns (tip_a, tip_b) in (row, col))
# --------------------------------------------------------------------------- #
def _contour(mask: np.ndarray):
    cnts, _ = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    return max(cnts, key=cv2.contourArea)


def _xy_to_rc(p):
    """Convert an (x, y) = (col, row) point to (row, col)."""
    p = np.asarray(p, dtype=np.float64)
    return np.array([p[1], p[0]])


def method_skeleton_endpoints(raw_path):
    return raw_path[0], raw_path[-1]


def method_medial_axis_extension(path, mask, k=6):
    def extend(idx):
        end = path[idx]
        ref = path[k] if idx == 0 else path[-1 - k]
        d = end - ref
        nrm = np.linalg.norm(d)
        if nrm < 1e-9:
            return end
        d = d / nrm
        p = end.astype(np.float64)
        step = 0.5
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


def _farthest_pair(pts: np.ndarray):
    best_d, best = -1.0, None
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            d = float(np.sum((pts[i] - pts[j]) ** 2))
            if d > best_d:
                best_d, best = d, (pts[i], pts[j])
    return best[0], best[1]


def method_max_feret(mask):
    hull = cv2.convexHull(_contour(mask)).reshape(-1, 2)  # (x, y)
    a, b = _farthest_pair(hull)
    return _xy_to_rc(a), _xy_to_rc(b)


def method_obb(mask):
    cnt = _contour(mask)
    box = cv2.boxPoints(cv2.minAreaRect(cnt))  # (4, 2) float (x, y)
    edges = [
        (float(np.linalg.norm(box[i] - box[(i + 1) % 4])), box[i], box[(i + 1) % 4])
        for i in range(4)
    ]
    edges.sort(key=lambda e: e[0])
    _, a1, b1 = edges[0]  # two shortest (opposite) edges
    _, a2, b2 = edges[1]
    return _xy_to_rc((a1 + b1) / 2), _xy_to_rc((a2 + b2) / 2)


def method_pca_fullmask(mask):
    coords = np.argwhere(mask).astype(np.float64)  # (M, 2) row, col
    centroid = coords.mean(axis=0)
    _, _, vh = np.linalg.svd(coords - centroid, full_matrices=False)
    axis = vh[0]
    proj = (coords - centroid) @ axis
    i_min, i_max = int(np.argmin(proj)), int(np.argmax(proj))
    return coords[i_min], coords[i_max]


def method_ellipse(mask):
    (cx, cy), (w, h), angle = cv2.fitEllipse(_contour(mask))
    # OpenCV's `angle` refers to the *width* side; when w < h the major axis is
    # perpendicular to it. Resolve the true major-axis direction.
    if h >= w:
        th = np.deg2rad(angle + 90)
    else:
        th = np.deg2rad(angle)
    major = max(w, h)
    u = np.array([np.cos(th), np.sin(th)])  # (x, y) space
    center = np.array([cx, cy])
    return _xy_to_rc(center + u * major / 2), _xy_to_rc(center - u * major / 2)


METHODS = [
    ("skeleton_endpoints", method_skeleton_endpoints, dict(needs_path=False)),
    ("medial_axis_extension", method_medial_axis_extension, dict(needs_path=True)),
    ("max_feret", method_max_feret, dict(needs_path=False)),
    ("obb", method_obb, dict(needs_path=False)),
    ("pca_fullmask", method_pca_fullmask, dict(needs_path=False)),
    ("ellipse", method_ellipse, dict(needs_path=False)),
]


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #
def category(ratio: float) -> str:
    if ratio < STRAIGHT_THRESHOLD:
        return "STRAIGHT"
    if ratio < CROOKED_THRESHOLD:
        return "SLIGHTLY_CROOKED"
    return "CROOKED"


def evaluate(tip_a, tip_b, path):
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


# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #
def run_roi(mask: np.ndarray, roi_bgr: np.ndarray) -> list[dict]:
    path, raw = extract_spine(mask)
    results = []
    for name, fn, opts in METHODS:
        try:
            if opts["needs_path"]:
                tip_a, tip_b = fn(path, mask)
            else:
                tip_a, tip_b = fn(raw if name == "skeleton_endpoints" else mask)
            m = evaluate(tip_a, tip_b, path)
        except Exception as e:  # noqa: BLE001
            results.append({"name": name, "error": str(e)})
            continue
        results.append(
            {
                "name": name,
                "tip_a": np.asarray(tip_a),
                "tip_b": np.asarray(tip_b),
                "cat": category(m["ratio"]),
                **m,
            }
        )
    return results, path


def plot_comparison(mask, roi_bgr, path, results, out_path: Path):
    rgb = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2RGB)
    n = len(results)
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    for ax, r in zip(axes.ravel(), results):
        ax.imshow(rgb)
        ax.imshow(mask, cmap="gray", alpha=0.35)
        ax.plot(path[:, 1], path[:, 0], "r-", lw=2)
        if "error" in r:
            ax.set_title(f"{r['name']}\nERROR: {r['error']}", fontsize=9)
            ax.axis("off")
            continue
        ta, tb = r["tip_a"], r["tip_b"]
        ax.plot([ta[1], tb[1]], [ta[0], tb[0]], "c--", lw=2)
        ax.plot([ta[1], tb[1]], [ta[0], tb[0]], "go", ms=9)
        ax.set_title(
            f"{r['name']}\n"
            f"chord={r['chord']:.1f}px  L={r['length']:.1f}px  "
            f"rms={r['rms']:.1f}px  ratio={r['ratio']:.4f}\n{r['cat']}",
            fontsize=9,
        )
        ax.axis("off")
    fig.suptitle(out_path.stem, fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=120)
    plt.close(fig)


def main():
    roi_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ROI_DIR
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(roi_dir.glob("*.png"))
    if not files:
        print(f"No PNG ROIs found in {roi_dir.resolve()}")
        return

    for p in files:
        roi = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if roi.ndim == 3 and roi.shape[2] == 4:
            mask = roi[:, :, 3] > 127
            roi_bgr = roi[:, :, :3]
        else:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            mask = gray > 127
            roi_bgr = roi

        print(f"\n=== {p.name} ===")
        print(f"{'method':<24}{'tip_a':>12}{'tip_b':>12}{'chord':>9}{'length':>9}"
              f"{'rms':>7}{'ratio':>9}  category")
        results, path = run_roi(mask, roi_bgr)
        for r in results:
            if "error" in r:
                print(f"{r['name']:<24}  ERROR: {r['error']}")
                continue
            ta = tuple(int(x) for x in r["tip_a"])
            tb = tuple(int(x) for x in r["tip_b"])
            print(f"{r['name']:<24}{str(ta):>12}{str(tb):>12}"
                  f"{r['chord']:>9.1f}{r['length']:>9.1f}{r['rms']:>7.1f}"
                  f"{r['ratio']:>9.4f}  {r['cat']}")

        out_path = out_dir / f"{p.stem}_tips.png"
        plot_comparison(mask, roi_bgr, path, results, out_path)
        print(f"  figure -> {out_path.resolve()}")


if __name__ == "__main__":
    main()
