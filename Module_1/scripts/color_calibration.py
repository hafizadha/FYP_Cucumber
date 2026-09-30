"""Colour-zone calibration tooling.

Two workflows, both FYP-2 scaffolding (no labelled data required to start):

1. ``label``  — paint per-pixel ground-truth zones onto cucumber ROIs.
2. ``eval``   — confusion matrix + per-class F1 of the current classifier vs
                labelled ROIs.
3. ``tune``   — grid-search key ``color`` thresholds to maximise macro-F1.

Label convention (stored in ``*_label.png`` beside each ROI):
    0 background  1 green  2 yellow  3 glare

Usage::

    python color_calibration.py label <roi_bgra.png>
    python color_calibration.py eval  <rois_dir>
    python color_calibration.py tune  <rois_dir>
"""
from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

import cv2
import numpy as np

from config import Color, load_config
from color_analysis import _classify

CFG = load_config()

LABEL_COLORS = {
    0: (0, 0, 0),
    1: (0, 200, 0),
    2: (0, 220, 255),
    3: (180, 180, 180),
}
ZONE_NAMES = {1: "green", 2: "yellow", 3: "glare"}


def predict_zones(roi_bgra: np.ndarray, cfg) -> np.ndarray:
    """Classify each pixel: 0 bg, 1 green, 2 yellow, 3 glare."""
    bgr = roi_bgra[:, :, :3]
    mask = roi_bgra[:, :, 3] > 0
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab)
    glare, yellow = _classify(hsv, lab, cfg)

    zones = np.zeros(bgr.shape[:2], dtype=np.uint8)
    zones[mask & yellow] = 2
    zones[mask & glare] = 3
    zones[mask & ~yellow & ~glare] = 1
    return zones


def _confusion(pred: np.ndarray, gt: np.ndarray) -> tuple[np.ndarray, float]:
    classes = sorted(set(ZONE_NAMES))
    cm = np.zeros((len(classes), len(classes)), dtype=np.int64)
    for i, c in enumerate(classes):
        for j, c2 in enumerate(classes):
            cm[i, j] = int(((gt == c) & (pred == c2)).sum())
    f1s = []
    for i in range(len(classes)):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        f1s.append(2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0)
    macro = float(np.mean(f1s))
    return cm, macro


def _label_path(roi_path: Path) -> Path:
    return roi_path.with_name(roi_path.stem + "_label.png")


def label_mode(roi_path: Path) -> None:
    img = cv2.imread(str(roi_path), cv2.IMREAD_UNCHANGED)
    if img is None or img.shape[2] != 4:
        raise SystemExit("expected a BGRA ROI image")
    mask = (img[:, :, 3] > 0).astype(np.uint8)
    labels = np.zeros(img.shape[:2], dtype=np.uint8)
    brush = [1]

    win = "label (keys 1-3 pick zone, q=save+quit)"
    cv2.namedWindow(win)

    def redraw():
        vis = img[:, :, :3].copy()
        vis[mask == 0] = 40
        for cid, col in LABEL_COLORS.items():
            vis[labels == cid] = col
        cv2.putText(vis, f"zone={ZONE_NAMES.get(brush[0], brush[0])}", (8, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.imshow(win, vis)

    drawing = [False]

    def on_mouse(event, x, y, *_):
        if event == cv2.EVENT_LBUTTONDOWN:
            drawing[0] = True
        elif event == cv2.EVENT_LBUTTONUP:
            drawing[0] = False
        if drawing[0]:
            cv2.circle(labels, (x, y), 4, brush[0], -1)
            redraw()

    cv2.setMouseCallback(win, on_mouse)
    redraw()
    while True:
        k = cv2.waitKey(20) & 0xFF
        if k == ord("q"):
            break
        if k in (ord("1"), ord("2"), ord("3")):
            brush[0] = int(chr(k))
            redraw()

    out = _label_path(roi_path)
    cv2.imwrite(str(out), labels)
    cv2.destroyAllWindows()
    print(f"saved {out}")


def eval_mode(rois_dir: Path) -> None:
    rois = sorted(rois_dir.glob("*.png")) if rois_dir.is_dir() else [rois_dir]
    labelled = [(p, _label_path(p)) for p in rois if _label_path(p).exists()]
    if not labelled:
        raise SystemExit("no ROIs with matching *_label.png found")

    total_cm = None
    for roi_path, lab_path in labelled:
        img = cv2.imread(str(roi_path), cv2.IMREAD_UNCHANGED)
        gt = cv2.imread(str(lab_path), cv2.IMREAD_GRAYSCALE)
        pred = predict_zones(img, CFG)
        cm, _ = _confusion(pred, gt)
        total_cm = cm if total_cm is None else total_cm + cm

    classes = list(ZONE_NAMES.values())
    print("confusion matrix (rows=GT, cols=pred):")
    print(" " * 8 + " ".join(f"{c[:6]:>6}" for c in classes))
    for i, c in enumerate(classes):
        print(f"{c[:6]:>6} " + " ".join(f"{total_cm[i, j]:>6}" for j in range(len(classes))))
    print(f"\nmacro-F1 = {_macro_from_cm(total_cm):.4f}")


def _macro_from_cm(cm: np.ndarray) -> float:
    f1s = []
    for i in range(cm.shape[0]):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        f1s.append(2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0)
    return float(np.mean(f1s))


def tune_mode(rois_dir: Path) -> None:
    rois = sorted(rois_dir.glob("*.png")) if rois_dir.is_dir() else [rois_dir]
    labelled = [(p, _label_path(p)) for p in rois if _label_path(p).exists()]
    if not labelled:
        raise SystemExit("no ROIs with matching *_label.png found")

    pairs = []
    for roi_path, lab_path in labelled:
        img = cv2.imread(str(roi_path), cv2.IMREAD_UNCHANGED)
        gt = cv2.imread(str(lab_path), cv2.IMREAD_GRAYSCALE)
        pairs.append((img, gt))

    grid = {
        "yellow_h_min": range(8, 20, 2),
        "yellow_b_min": range(0, 16, 4),
    }

    best = (None, -1.0)
    for name, values in grid.items():
        for v in values:
            new_color = dataclasses.replace(CFG.color, **{name: v})
            new_cfg = dataclasses.replace(CFG, color=new_color)
            cm = np.zeros((3, 3), dtype=np.int64)
            for img, gt in pairs:
                pred = predict_zones(img, new_cfg)
                cm2, _ = _confusion(pred, gt)
                cm += cm2
            score = _macro_from_cm(cm)
            if score > best[1]:
                best = ({name: v}, score)

    name, value = next(iter(best[0].items()))
    print(f"best single-param step: {name} = {value}  (macro-F1 {best[1]:.4f})")
    print("note: run iteratively / extend the grid for joint optimisation; "
          "apply results to config.yaml manually.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="colour-zone calibration tooling")
    p.add_argument("mode", choices=["label", "eval", "tune"])
    p.add_argument("path", type=Path)
    args = p.parse_args()
    {"label": label_mode, "eval": eval_mode, "tune": tune_mode}[args.mode](args.path)
