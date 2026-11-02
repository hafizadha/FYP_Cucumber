"""Run input-image segmentation and save before/after curvature-tip comparisons.

Usage: python3 tools/compare_curvature_tips.py [--reuse-rois] [--device cpu]
Outputs live separately from the normal grading outputs and summary.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import cv2
import matplotlib
import numpy as np
from skan import Skeleton
from skimage.morphology import skeletonize

matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'Module_1' / 'scripts'))
from config import load_config
from curvature_analysis import (
    SMOOTH_WINDOW, _evaluate_chord, _moving_average, _resample_uniform,
    _smooth_spine, analyze_mask,
)
from mask_utils import clean_mask


def legacy(mask):
    """Reproduce the previous longest-single-branch, unextended calculation."""
    graph = Skeleton(skeletonize(mask).astype(np.uint8))
    raw = graph.path_coordinates(int(np.argmax(graph.path_lengths()))).astype(float)
    path = _moving_average(raw, SMOOTH_WINDOW)
    path[0], path[-1] = raw[0], raw[-1]
    path = _smooth_spine(_resample_uniform(path), raw[0], raw[-1])
    return path, _evaluate_chord(raw[0], raw[-1], path)


def segment(cfg, output, device):
    from ultralytics import YOLO

    model = YOLO(str(cfg.paths.cucumber_seg))
    manifest = []
    for source in sorted(cfg.paths.input_images.iterdir()):
        if source.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff'}:
            continue
        result = model.predict(
            str(source), imgsz=cfg.inference.imgsz, conf=cfg.inference.conf,
            iou=cfg.inference.iou, retina_masks=cfg.inference.retina_masks,
            device=device, verbose=False,
        )[0]
        entries = []
        if result.masks is not None:
            for index, raw in enumerate(result.masks.data.cpu().numpy()):
                image = result.orig_img
                if raw.shape != image.shape[:2]:
                    raw = cv2.resize(raw, image.shape[1::-1], interpolation=cv2.INTER_NEAREST)
                mask = clean_mask(raw > 0.5)
                ys, xs = np.nonzero(mask)
                if not len(xs):
                    continue
                y1, y2 = max(0, ys.min()-3), min(mask.shape[0], ys.max()+4)
                x1, x2 = max(0, xs.min()-3), min(mask.shape[1], xs.max()+4)
                roi = cv2.cvtColor(image[y1:y2, x1:x2], cv2.COLOR_BGR2BGRA)
                roi[:, :, 3] = mask[y1:y2, x1:x2].astype(np.uint8) * 255
                name = f'{source.stem}_cuke{index:02}.png'
                cv2.imwrite(str(output / 'rois' / name), roi)
                entries.append(name)
        manifest.append({'image': source.name, 'rois': entries})
        print(f'{source.name}: {len(entries)} cucumber(s)', flush=True)
    (output / 'detections.json').write_text(json.dumps(manifest, indent=2))
    return [output / 'rois' / name for entry in manifest for name in entry['rois']]


def draw(ax, roi, path, title, colour):
    image = roi[:, :, :3].copy()
    image[roi[:, :, 3] == 0] = 35
    ax.imshow(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    ax.plot(path[:, 1], path[:, 0], color=colour, lw=1.7)
    ax.scatter(path[[0, -1], 1], path[[0, -1], 0], c=colour, s=24, zorder=3)
    ax.set_title(title, fontsize=10)
    ax.axis('off')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reuse-rois', action='store_true')
    parser.add_argument('--device', default='cpu')
    parser.add_argument('--output', type=Path,
                        default=ROOT / 'Module_1/images/curvature_tip_review')
    args = parser.parse_args()
    cfg, output = load_config(), args.output.resolve()
    (output / 'rois').mkdir(parents=True, exist_ok=True)
    (output / 'comparisons').mkdir(exist_ok=True)
    if args.reuse_rois:
        manifest = output / 'detections.json'
        paths = ([output / 'rois' / name for entry in json.loads(manifest.read_text())
                  for name in entry['rois']] if manifest.exists()
                 else sorted((output / 'rois').glob('*.png')))
    else:
        paths = segment(cfg, output, args.device)
    if not paths:
        raise ValueError('No cucumber ROIs found at the configured detection threshold.')
    fig, axes = plt.subplots(int(np.ceil(len(paths)/4)), 4,
                             figsize=(16, 4 * int(np.ceil(len(paths)/4))), squeeze=False)
    rows = []
    for ax, path in zip(axes.flat, paths):
        roi = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        mask = roi[:, :, 3] > 0
        old_path, old = legacy(mask)
        # Prime library/JIT setup before measuring steady-state analysis.
        new = analyze_mask(mask, roi[:, :, :3])
        timings = []
        for _ in range(3):
            start = time.perf_counter()
            new = analyze_mask(mask, roi[:, :, :3])
            timings.append((time.perf_counter() - start) * 1000)
        edge_distance = cv2.distanceTransform(np.pad(mask.astype(np.uint8), 1),
                                             cv2.DIST_L2, 5)[1:-1, 1:-1]
        old_pixels = np.rint(old_path[[0, -1]]).astype(int)
        new_pixels = np.rint(new.path[[0, -1]]).astype(int)
        spine_pixels = np.rint(new.path).astype(int)
        assert np.all(mask[spine_pixels[:, 0], spine_pixels[:, 1]]), path.name
        before = edge_distance[old_pixels[:, 0], old_pixels[:, 1]]
        after = edge_distance[new_pixels[:, 0], new_pixels[:, 1]]
        assert np.all(mask[new_pixels[:, 0], new_pixels[:, 1]])
        assert np.all(after <= 1.4), (path.name, after)
        old_cat = 'CROOKED' if old['ratio'] >= cfg.curvature.crooked_threshold else 'STRAIGHT'
        rows.append(dict(
            roi=path.name, old_ratio=old['ratio'], new_ratio=new.ratio,
            old_category=old_cat, new_category=new.category,
            old_length_px=old['length'], new_length_px=new.spine_length,
            old_tip_a_edge_distance_px=float(before[0]),
            old_tip_b_edge_distance_px=float(before[1]),
            new_tip_a_edge_distance_px=float(after[0]),
            new_tip_b_edge_distance_px=float(after[1]),
            analysis_ms=float(np.median(timings)),
        ))
        detail, pair = plt.subplots(1, 2, figsize=(9, 6))
        draw(pair[0], roi, old_path, f'Before: skeleton ends\nratio={old["ratio"]:.4f}', '#ff8c69')
        draw(pair[1], roi, new.path, f'After: mask-boundary tips\nratio={new.ratio:.4f}', '#45e6b0')
        detail.suptitle(path.stem)
        detail.tight_layout()
        detail.savefig(output / 'comparisons' / path.name, dpi=160)
        plt.close(detail)
        draw(ax, roi, new.path, f'{path.stem}\nratio {old["ratio"]:.3f} → {new.ratio:.3f}', '#45e6b0')
        ax.scatter(old_path[[0, -1], 1], old_path[[0, -1], 0],
                   edgecolors='#ff8c69', facecolors='none', s=45, lw=1.5, zorder=4)
        print(f'{path.stem}: old tip distances {before.round(1)} -> {after.round(1)} px', flush=True)
    for ax in list(axes.flat)[len(paths):]:
        ax.axis('off')
    fig.suptitle('Tip extension — green: new spine/tips; orange rings: previous skeleton ends', fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(output / 'overview.png', dpi=140)
    plt.close(fig)
    with (output / 'comparison.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f'Results: {output}', flush=True)


if __name__ == '__main__':
    main()
