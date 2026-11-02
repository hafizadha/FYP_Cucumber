# Curvature tip extension — input-image comparison

The production change is in `Module_1/scripts/curvature_analysis.py` on branch
`optimize`. No additional dependencies are needed.

## Method

1. Skeletonize the clean mask with scikit-image. Use the skan pixel graph and
   SciPy Dijkstra to select the longest endpoint-to-endpoint route, including
   routes that pass through branch junctions.
2. At each end, fit a short local tangent with OpenCV `fitLine`. The fitting
   length is about one local cucumber diameter, obtained with `distanceTransform`.
3. Follow that tangent outward at half-pixel steps. Stop at the first background
   pixel or image edge; keep the last foreground pixel as the mask tip. Append
   these extensions, then use the existing resampling, smoothing and RMS/chord score.

The first-exit rule prevents a ray from jumping across the empty space inside a
strongly curved cucumber and finding the opposite arm. Curvature thresholds are
unchanged. The plot label now explicitly says RMS/chord (its actual denominator).

## Results

All 14 input images were run through the existing segmentation weights with
imgsz=1024, confidence=0.8, IoU=0.7 and retina masks. There were 14 cucumber masks
across 13 images: `ripe.jpeg` contains two detections; `images.jpeg` has no detection
at the existing threshold. See `detections.json` for the full list.

The same saved, cleaned masks were used for both calculations. The baseline
reproduces the previous longest-single-branch path with unextended endpoints.

- **28/28 extended endpoints** land on foreground boundary pixels (distance to
  nearest background pixel <= 1.4 px, with outside-image pixels treated as background).
- All 14 reconstructed spines remain inside their masks.
- Previous endpoints had median distance **37.6 px** from background; the maximum
  was **120.6 px**. Image sizes vary, so these are not physical-length errors.
- All 14 curvature categories remain unchanged at the existing 0.2 threshold.
  Numerical ratios and spine lengths change because the chord/spine now reach
  the boundary. The largest ratio change here is `crooked2`, 0.3516 → 0.4025.
- Ten synthetic regression cases pass: rotated ellipses, curved round caps,
  branching skeletons, first-exit behavior, and empty masks. The known-geometry
  endpoint tolerances are 4 px for ellipses and 5 px for curved caps.

`overview.png` shows the new spine/tips in green and the previous endpoints as
orange rings. `comparisons/` contains full-size before/after pairs for every ROI;
`comparison.csv` contains ratios, lengths, boundary distances and CPU timings.
Timings are per-mask steady-state analysis, not complete inference, and are
measurements on this laptop rather than the Jetson.

![Overview](overview.png)

## Repeat

From the `FYP_Cucumber` repository root:

```bash
python3 tools/compare_curvature_tips.py
# Compare the cached masks without repeating model inference:
python3 tools/compare_curvature_tips.py --reuse-rois
# Geometry regression tests:
python3 -m pytest Module_1/test/test_curvature_tips.py -q
```

On environments with read-only home/package directories, point caches at writable
locations, e.g. `NUMBA_CACHE_DIR=/tmp/cucumber-numba` and
`MPLCONFIGDIR=/tmp/cucumber-mpl`.

These checks establish geometry and mask-boundary coverage. The real photos do
not have manually annotated anatomical tip landmarks, so they do not establish
a numerical anatomical-tip accuracy. A cut-off or incorrect segmentation cannot
reveal the missing physical tip; the algorithm reaches the available mask edge.
