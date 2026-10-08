# Curvature Analysis — Skeleton, Tip Extension & Chord RMS Deviation

## 1. Overview

Curvature analysis measures how "bent" a cucumber is relative to its own length,
producing a single **scale-invariant, dimensionless ratio** that maps directly
onto the UN/ECE FFV-26 grading language (bend per unit length).

The method is a classical machine-vision pipeline with three stages:

1. **Skeletonisation** — reduce the binary mask to a one-pixel centreline (the spine).
2. **Tip extension** — recover the *true* cucumber tips, which the skeleton erodes short of.
3. **Chord RMS deviation** — measure how far the spine bows away from the tip-to-tip chord.

> The tip-extension and chord-deviation stages are the outcome of an R&D study
> (`scripts/tip_detection_compare.py`, `scripts/spine_extension.py`). The main
> pipeline imports those R&D functions directly, so the production result is
> numerically identical to the validated R&D result.

---

## 2. Why This Method

| Requirement | How it is met |
|---|---|
| **Scale invariance** | Ratio = RMS deviation ÷ chord length → dimensionless, size-independent. |
| **Standards compliance** | Maps to UN/ECE FFV-26 "≤ 10 mm bend per 10 cm" geometric tolerance. |
| **Robustness to mask noise** | RMS averages `N` squared deviations; a few noisy pixels contribute `ε²/N`, not their raw magnitude. |
| **True tip recovery** | Skeleton ends are eroded ~1–5 px short of the physical tip; the medial-axis extension recovers them. |
| **Auditability** | A deterministic, interpretable number a human can verify with a ruler. |

---

## 3. Module Architecture

```
Module_1/scripts/
├── curvature_analysis.py      # MAIN ENTRY — analyze_mask(), grading thresholds, plotting
├── tip_detection_compare.py   # R&D — method_medial_axis_extension(), evaluate()
├── spine_extension.py         # R&D — extract_spine(), _resample_uniform(), _smooth_spine()
├── mask_utils.py              # clean_mask() — largest component + hole filling
└── config.yaml                # curvature thresholds + smooth_window
```

`curvature_analysis.analyze_mask()` imports the R&D functions directly (no copies),
guaranteeing zero drift between the research harness and the production pipeline.

| Stage | Function | Source |
|---|---|---|
| Mask cleaning | `clean_mask()` | `mask_utils.py` |
| Skeleton spine | `extract_spine()` | `spine_extension.py` |
| Tip detection | `method_medial_axis_extension()` | `tip_detection_compare.py` |
| Spine resample + smooth | `_resample_uniform()`, `_smooth_spine()` | `spine_extension.py` |
| Chord / RMS / ratio | `evaluate()` | `tip_detection_compare.py` |
| Classification | inline in `analyze_mask()` | `curvature_analysis.py` (thresholds from `config.yaml`) |

---

## 4. Flow of Method

```mermaid
flowchart TD
    A[Binary cucumber mask<br/>from YOLOv11-seg] --> B["clean_mask()<br/>largest component + fill holes"]
    B --> C["skeletonize()<br/>1-px medial axis"]
    C --> D["Skeleton longest path<br/>(skan)"]
    D --> E["SavGol smooth<br/>window = 9"]
    E --> F["Tip detection<br/>method_medial_axis_extension()"]
    F --> G["Build tip traces +<br/>extend spine"]
    G --> H["Resample uniform (1.0 px)<br/>+ SavGol smooth (30 px)"]
    H --> I["Tip-to-tip chord<br/>(true tips)"]
    I --> J["RMS perpendicular<br/>deviation"]
    J --> K["ratio = RMS / chord"]
    K --> L{"ratio < 0.05?"}
    L -- yes --> M[STRAIGHT]
    L -- no --> N{"ratio < 0.20?"}
    N -- yes --> O[SLIGHTLY_CROOKED]
    N -- no --> P[CROOKED]
```

---

## 5. Step-by-Step Algorithm

### Step 1 — Binary Mask Input
The YOLOv11-seg model outputs a pixel-accurate binary mask per cucumber. The mask
is cleaned by `clean_mask()`: keep only the largest 8-connected component and fill
interior holes, so floating fragments and spurs do not distort the skeleton.

```python
def clean_mask(mask):
    labels, n = label(mask, connectivity=2, return_num=True)
    largest = labels == (np.bincount(labels.ravel())[1:].argmax() + 1)
    return binary_fill_holes(largest)
```

### Step 2 — Skeletonisation
`skimage.morphology.skeletonize()` thins the mask to a single-pixel-wide medial
axis — the geometrical backbone running tip-to-tip.

```python
skel = skeletonize(mask)
```

### Step 3 — Longest-Path Extraction
`skan.Skeleton` builds the topological skeleton graph; `path_coordinates(longest)`
returns the **longest continuous path** (the main spine). Short branches from
surface bumps or noise are discarded.

```python
obj = Skeleton(skel.astype(np.uint8))
longest = int(np.argmax(obj.path_lengths()))
raw = obj.path_coordinates(longest).astype(np.float64)
```

### Step 4 — Skeleton Smoothing
A **Savitzky–Golay filter** (`window = 9`, order 2) removes the ~1 px "staircase"
zigzag that skeletonisation introduces on diagonal segments, while preserving the
macroscopic bend.

```python
path[:, 0] = savgol_filter(raw[:, 0], window=9, polyorder=2)
path[:, 1] = savgol_filter(raw[:, 1], window=9, polyorder=2)
```

### Step 5 — Tip Detection (Medial-Axis Extension)
The skeleton ends a few pixels short of the real tip (skeletonisation erodes the
ends). For each endpoint, the **true tip** is recovered by walking outward along
the local tangent until the mask boundary is reached.

```python
def extend(idx):
    end = path[idx]
    ref = path[k] if idx == 0 else path[-1 - k]      # k = 6
    d = (end - ref) / np.linalg.norm(end - ref)      # unit tangent
    p = end.astype(np.float64)
    for _ in range(int(1e4)):
        nxt = p + d * 0.5                            # step = 0.5 px
        r, c = int(round(nxt[0])), int(round(nxt[1]))
        if not mask[r, c]:                           # left the mask
            break
        p = nxt
    return p                                         # last inside point = tip

tip_a, tip_b = extend(0), extend(len(path) - 1)
```

### Step 6 — Spine Extension
The straight-ray traces from each skeleton endpoint to its detected tip are
concatenated with the skeleton spine, then resampled and smoothed into the final
tip-to-tip centreline.

```python
raw_spine = np.vstack([trace_a[::-1], path, trace_b])
spine = _resample_uniform(raw_spine)        # 1.0 px spacing
spine = _smooth_spine(spine, tip_a, tip_b)  # SavGol window = 30
```

### Step 7 — Tip-to-Tip Chord
A straight line joins the two true tips. Its length is the **chord** — the length
the cucumber *would* have if it were perfectly straight.

### Step 8 — RMS Perpendicular Deviation
For every spine point, the perpendicular distance to the chord is computed, and the
**Root Mean Square** is taken.

```python
def evaluate(tip_a, tip_b, path):
    d = tip_b - tip_a
    chord = np.linalg.norm(d)
    u = d / chord                                 # chord unit vector
    v = path - tip_a
    perp = v[:, 0] * u[1] - v[:, 1] * u[0]       # perpendicular distance
    rms = np.sqrt(np.mean(perp ** 2))
    return {"chord": chord, "rms": rms, "ratio": rms / chord}
```

### Step 9 — Normalisation (Curvature Ratio)

```python
curvature_ratio = rms / chord
```

This dimensionless ratio is scale-invariant: a 10 cm and a 30 cm cucumber with the
same relative bend yield the same value.

### Step 10 — Classification

```python
if ratio < CFG.curvature.straight_threshold:
    category = "STRAIGHT"
elif ratio < CFG.curvature.crooked_threshold:
    category = "SLIGHTLY_CROOKED"
else:
    category = "CROOKED"
```

| Category | Condition | UN/ECE FFV-26 mapping |
|---|---|---|
| **STRAIGHT** | `ratio < 0.05` | Class I tolerance |
| **SLIGHTLY_CROOKED** | `0.05 ≤ ratio < 0.20` | Class II tolerance band |
| **CROOKED** | `ratio ≥ 0.20` | Exceeds Class II → reject |

---
lass I tolerance |
| **SLIGHTLY_CROOKED** | `0.05 ≤ ratio < 0.20` | Class II tolerance band |
| **CROOKED** | `ratio ≥ 0.20` | Exceeds Class II → reject |

---

## 6. Parameters

| Parameter | Value | Location | Purpose |
|---|---|---|---|
| `smooth_window` | 9 | `config.yaml → curvature` | SavGol window (px) for skeleton smoothing |
| `k` | 6 | `tip_detection_compare.py` | Tangent reference offset for tip walk |
| `step` | 0.5 px | `tip_detection_compare.py` | Tip-walk advance per iteration |
| `RESAMPLE_SPACING` | 1.0 px | `spine_extension.py` | Uniform spacing of the extended spine |
| `SPINE_SMOOTH_WINDOW` | 30 px | `spine_extension.py` | SavGol window on the resampled spine |
| `straight_threshold` | 0.05 | `config.yaml → curvature` | STRAIGHT ceiling |
| `crooked_threshold` | 0.20 | `config.yaml → curvature` | CROOKED floor |

> The tip-walk and spine-smoothing constants live inside the R&D scripts
> (`spine_extension.py`, `tip_detection_compare.py`), which are kept as-is. Only the
> grading thresholds and the skeleton `smooth_window` are config-driven.

---

## 7. Why the Tip Must Be Extended (not the raw skeleton endpoint)

The plain skeleton ends ~1–5 px short of the physical cucumber tip because
skeletonisation erodes narrow, tapered ends. Using the raw endpoints:

- **shorter chord** → slightly *over-estimates* the ratio (conservative, but imprecise);
- the tips themselves are the *straightest* part of the cucumber, so their loss is
  mostly invisible in the RMS numerator.

Recovering the true tips makes both the chord and the spine span the full cucumber,
so the ratio measures genuine bowing rather than skeleton-erosion bias. The R&D
study confirmed the medial-axis extension (`tip_detection_compare.py`, method 1) as
the best tip detector, and `spine_extension.py` as the productionised spine-extension
implementation.

---

## 8. Outputs

`analyze_mask()` returns a `CucumberMetrics` object:

| Field | Meaning |
|---|---|
| `category` | STRAIGHT / SLIGHTLY_CROOKED / CROOKED |
| `ratio` | curvature ratio (RMS / chord) |
| `rms` | RMS perpendicular deviation (px) |
| `chord` | tip-to-tip chord length (px) |
| `spine_length` | tip-to-tip arc length along the spine (px) |
| `tips` | detected true tips `(tip_a, tip_b)` |
| `path` | extended + smoothed spine |
| `skeleton_path` | skeleton centreline (pre-extension) |

Visualisation (`plot_step_by_step()`) renders a 4-panel storyboard showing the
original ROI, the mask, the skeleton + extended spine + tips, and the RMS-deviation
heatmap against the tip-to-tip chord.

---

## 9. References

- Clement, J. et al. (2013) — chord-based curvature classification of cucumbers
  against the European Commission regulation (99% accuracy).
- UN/ECE FFV-26 — marketing standard for cucumbers (bend tolerance per unit length).
- Kashyap et al. (2022) — RMS curvature as a global shape descriptor.
